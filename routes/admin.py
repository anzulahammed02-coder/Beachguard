import csv
import io
from datetime import timedelta

from flask import Blueprint, Response, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from extensions import db
from forms import ReopenForm
from models import (Report, User, ROLES, WASTE_TYPES, log_event, utcnow,
                    STATUS_REPORTED, STATUS_CLEANED)
from services import count_by, filter_reports, platform_stats, get_hotspots
from utils import csv_safe, delete_image, roles_required

bp = Blueprint('admin', __name__, url_prefix='/admin')


@bp.route('/')
@roles_required('admin')
def index():
    today = utcnow().date()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    since = utcnow() - timedelta(days=14)
    per_day = {d: 0 for d in days}
    for r in Report.query.filter(Report.created_at >= since).all():
        if r.created_at.date() in per_day:
            per_day[r.created_at.date()] += 1

    cleaned = Report.query.filter(Report.cleaned_at.isnot(None), Report.status == STATUS_CLEANED).all()
    hours = [(r.cleaned_at - r.created_at).total_seconds() / 3600 for r in cleaned]
    avg_days = round(sum(hours) / len(hours) / 24, 1) if hours else None

    by_type, by_sev, by_status = count_by(Report.waste_type), count_by(Report.severity), count_by(Report.status)
    charts = {
        'daily': {'labels': [d.strftime('%d %b') for d in days], 'data': list(per_day.values())},
        'types': {'labels': [WASTE_TYPES.get(k, k) for k in by_type], 'data': list(by_type.values())},
        'severity': {'labels': ['Low', 'Medium', 'High'],
                     'data': [by_sev.get('low', 0), by_sev.get('medium', 0), by_sev.get('high', 0)]},
        'status': {'labels': ['Pending', 'Assigned', 'Cleaned'],
                   'data': [by_status.get('reported', 0), by_status.get('assigned', 0), by_status.get('cleaned', 0)]},
    }
    awaiting = (Report.query.filter_by(status=STATUS_CLEANED, verified=False)
                .order_by(Report.cleaned_at.desc()).limit(5).all())
    cfg = current_app.config
    return render_template(
        'admin/index.html', stats=platform_stats(), charts=charts, avg_days=avg_days, awaiting=awaiting,
        users_total=User.query.count(),
        hotspots=len(get_hotspots(cfg['HOTSPOT_RADIUS_KM'], cfg['HOTSPOT_MIN_REPORTS'])),
        verified=Report.query.filter_by(verified=True).count())


@bp.route('/reports')
@roles_required('admin')
def reports():
    page = request.args.get('page', 1, type=int)
    pagination = filter_reports(request.args).paginate(
        page=page, per_page=current_app.config['ADMIN_PER_PAGE'], error_out=False)
    args = {k: v for k, v in request.args.items() if k != 'page' and v}
    return render_template('admin/reports.html', pagination=pagination, args=args,
                           waste_types=WASTE_TYPES, reopen_form=ReopenForm())


@bp.post('/report/<int:report_id>/verify')
@roles_required('admin')
def verify(report_id):
    report = db.get_or_404(Report, report_id)
    if report.status != STATUS_CLEANED:
        flash('Only cleaned reports can be verified.', 'warning')
    else:
        report.verified, report.verified_at = True, utcnow()
        log_event(report, 'verified', current_user, 'Cleanup proof verified by admin')
        db.session.commit()
        flash('Cleanup verified ✔ (+10 bonus points for the volunteer).', 'success')
    return redirect(request.referrer or url_for('admin.reports'))


@bp.post('/report/<int:report_id>/reopen')
@roles_required('admin')
def reopen(report_id):
    report = db.get_or_404(Report, report_id)
    form = ReopenForm()
    if report.status != STATUS_CLEANED:
        flash('Only cleaned reports can be re-opened.', 'warning')
    else:
        note = (form.note.data or '').strip() or 'Proof rejected — area still needs cleaning'
        delete_image(report.proof_path)
        report.status, report.assigned_to, report.assigned_at = STATUS_REPORTED, None, None
        report.proof_path = report.proof_note = report.cleaned_at = report.verified_at = None
        report.verified = False
        log_event(report, 'reopened', current_user, note)
        db.session.commit()
        flash('Report re-opened and returned to the volunteer pool.', 'info')
    return redirect(request.referrer or url_for('admin.reports'))


@bp.route('/users')
@roles_required('admin')
def users():
    return render_template('admin/users.html', users=User.query.order_by(User.created_at.desc()).all(), roles=ROLES)


@bp.post('/users/<int:user_id>/role')
@roles_required('admin')
def set_role(user_id):
    user = db.get_or_404(User, user_id)
    role = request.form.get('role')
    if role not in ROLES:
        flash('Unknown role.', 'danger')
    elif user.id == current_user.id:
        flash("You can't change your own role (prevents locking yourself out).", 'warning')
    else:
        user.role = role
        db.session.commit()
        flash(f'{user.name} is now a {role}.', 'success')
    return redirect(url_for('admin.users'))


@bp.route('/export.csv')
@roles_required('admin')
def export_csv():
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(['id', 'title', 'waste_type', 'severity', 'status', 'verified', 'latitude', 'longitude',
                     'reporter', 'volunteer', 'created_at', 'cleaned_at'])
    for r in filter_reports(request.args).all():
        writer.writerow([r.id, csv_safe(r.display_title), r.waste_type, r.severity, r.status, r.verified,
                         r.latitude, r.longitude, csv_safe(r.reporter.name if r.reporter else ''),
                         csv_safe(r.volunteer.name if r.volunteer else ''),
                         r.created_at.isoformat(), r.cleaned_at.isoformat() if r.cleaned_at else ''])
    return Response(buf.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': 'attachment; filename=beachguard_reports.csv'})
