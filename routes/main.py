from flask import Blueprint, current_app, render_template
from flask_login import current_user, login_required

from models import Report, STATUS_REPORTED, STATUS_ASSIGNED, STATUS_CLEANED
from services import platform_stats, active_alerts, get_hotspots, leaderboard

bp = Blueprint('main', __name__)


@bp.route('/')
def index():
    return render_template(
        'index.html',
        stats=platform_stats(),
        alerts=active_alerts(limit=3),
        recent=Report.query.order_by(Report.created_at.desc()).limit(6).all(),
        top=leaderboard(limit=3),
    )


@bp.route('/map')
def map_view():
    return render_template('map.html')


@bp.route('/alerts')
def alerts():
    cfg = current_app.config
    return render_template(
        'alerts.html',
        alerts=active_alerts(),
        hotspots=get_hotspots(cfg['HOTSPOT_RADIUS_KM'], cfg['HOTSPOT_MIN_REPORTS']),
        stats=platform_stats(),
    )


@bp.route('/volunteers')
def volunteers():
    return render_template('volunteers.html', rows=leaderboard(), stats=platform_stats())


@bp.route('/dashboard')
@login_required
def dashboard():
    my_reports = current_user.reports.order_by(Report.created_at.desc()).all()
    active_tasks = current_user.tasks.filter_by(status=STATUS_ASSIGNED).order_by(Report.assigned_at.desc()).all()
    done_tasks = current_user.tasks.filter_by(status=STATUS_CLEANED).order_by(Report.cleaned_at.desc()).all()
    available = []
    if current_user.is_volunteer:
        available = (Report.query.filter_by(status=STATUS_REPORTED)
                     .order_by(Report.severity.desc(), Report.created_at.desc()).limit(4).all())
    return render_template(
        'dashboard.html', my_reports=my_reports, active_tasks=active_tasks,
        done_tasks=done_tasks, available=available,
        resolved=sum(1 for r in my_reports if r.status == STATUS_CLEANED),
    )
