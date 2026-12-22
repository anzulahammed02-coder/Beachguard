from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from forms import ProofForm, ReportForm
from models import (Report, WASTE_TYPES, log_event, utcnow,
                    STATUS_REPORTED, STATUS_ASSIGNED, STATUS_CLEANED)
from services import filter_reports
from utils import delete_image, haversine_km, roles_required, save_image

bp = Blueprint('reports', __name__)


def _back(report_id):
    return redirect(url_for('reports.detail', report_id=report_id))


@bp.route('/reports')
def listing():
    page = request.args.get('page', 1, type=int)
    pagination = filter_reports(request.args).paginate(
        page=page, per_page=current_app.config['REPORTS_PER_PAGE'], error_out=False)
    args = {k: v for k, v in request.args.items() if k != 'page' and v}
    return render_template('reports.html', pagination=pagination, args=args, waste_types=WASTE_TYPES)


@bp.route('/report', methods=['GET', 'POST'])
@login_required
def new():
    form = ReportForm()
    if form.validate_on_submit():
        try:
            image_path = save_image(form.image.data)
        except ValueError as exc:
            form.image.errors = list(form.image.errors) + [str(exc)]
            return render_template('report.html', form=form)
        report = Report(
            title=(form.title.data or '').strip() or None,
            description=(form.description.data or '').strip() or None,
            waste_type=form.waste_type.data, severity=form.severity.data,
            latitude=form.latitude.data, longitude=form.longitude.data,
            image_path=image_path, user_id=current_user.id)
        db.session.add(report)
        db.session.flush()
        log_event(report, 'reported', current_user, 'Report submitted')
        db.session.commit()
        flash('Report submitted! Volunteers can now see it on the map. 🙏', 'success')
        return _back(report.id)
    return render_template('report.html', form=form)


@bp.route('/report/<int:report_id>')
def detail(report_id):
    report = db.get_or_404(Report, report_id)
    nearby = sorted(
        ((haversine_km(report.latitude, report.longitude, o.latitude, o.longitude), o)
         for o in Report.query.filter(Report.id != report.id, Report.status != STATUS_CLEANED).all()),
        key=lambda pair: pair[0])
    nearby = [(round(d, 1), o) for d, o in nearby if d <= 5][:3]

    user = current_user if current_user.is_authenticated else None
    is_assignee = bool(user and report.assigned_to == user.id)
    return render_template(
        'report_detail.html', report=report, nearby=nearby, proof_form=ProofForm(),
        can_claim=bool(user and user.is_volunteer and report.status == STATUS_REPORTED),
        can_release=bool(report.status == STATUS_ASSIGNED and (is_assignee or (user and user.is_admin))),
        can_complete=bool(report.status == STATUS_ASSIGNED and is_assignee),
        can_delete=bool(user and (user.is_admin or (report.user_id == user.id and report.status == STATUS_REPORTED))),
    )


@bp.post('/report/<int:report_id>/claim')
@roles_required('volunteer', 'admin')
def claim(report_id):
    report = db.get_or_404(Report, report_id)
    # atomic compare-and-set so two volunteers can't claim the same report
    updated = Report.query.filter_by(id=report.id, status=STATUS_REPORTED).update(
        {'status': STATUS_ASSIGNED, 'assigned_to': current_user.id, 'assigned_at': utcnow()})
    if not updated:
        db.session.rollback()
        flash('Someone else already claimed this report.', 'warning')
        return _back(report.id)
    log_event(report, 'claimed', current_user, 'Volunteer claimed the cleanup')
    db.session.commit()
    flash("You've claimed this cleanup. Upload a proof photo once it's done! 🧹", 'success')
    return _back(report.id)


@bp.post('/report/<int:report_id>/release')
@login_required
def release(report_id):
    report = db.get_or_404(Report, report_id)
    if report.status != STATUS_ASSIGNED or not (current_user.is_admin or report.assigned_to == current_user.id):
        flash('You cannot release this report.', 'danger')
        return _back(report.id)
    report.status, report.assigned_to, report.assigned_at = STATUS_REPORTED, None, None
    log_event(report, 'released', current_user, 'Report released back to the pool')
    db.session.commit()
    flash('Report released — other volunteers can claim it now.', 'info')
    return _back(report.id)


@bp.post('/report/<int:report_id>/complete')
@login_required
def complete(report_id):
    report = db.get_or_404(Report, report_id)
    if report.status != STATUS_ASSIGNED or report.assigned_to != current_user.id:
        flash('Only the assigned volunteer can complete this cleanup.', 'danger')
        return _back(report.id)
    form = ProofForm()
    if not form.validate_on_submit():
        for errs in form.errors.values():
            for err in errs:
                flash(err, 'danger')
        return _back(report.id)
    try:
        proof = save_image(form.proof.data)
    except ValueError as exc:
        flash(str(exc), 'danger')
        return _back(report.id)
    report.status, report.proof_path = STATUS_CLEANED, proof
    report.proof_note = (form.note.data or '').strip() or None
    report.cleaned_at, report.verified = utcnow(), False
    log_event(report, 'cleaned', current_user, report.proof_note or 'Cleanup completed with proof photo')
    db.session.commit()
    flash('Cleanup recorded — thank you! An admin will verify your proof. 🎉', 'success')
    return _back(report.id)


@bp.post('/report/<int:report_id>/delete')
@login_required
def delete(report_id):
    report = db.get_or_404(Report, report_id)
    owner_ok = report.user_id == current_user.id and report.status == STATUS_REPORTED
    if not (current_user.is_admin or owner_ok):
        flash('You cannot delete this report.', 'danger')
        return _back(report.id)
    delete_image(report.image_path)
    delete_image(report.proof_path)
    db.session.delete(report)
    db.session.commit()
    flash('Report deleted.', 'info')
    return redirect(url_for('reports.listing'))
