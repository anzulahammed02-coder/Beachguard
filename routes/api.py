from flask import Blueprint, current_app, jsonify, request

from extensions import db
from models import Report
from services import alerts_near, filter_reports, get_hotspots, platform_stats

bp = Blueprint('api', __name__, url_prefix='/api')


@bp.route('/reports')
def reports():
    """All reports (supports ?status=&severity=&type=&q=&sort=)."""
    return jsonify([r.to_dict() for r in filter_reports(request.args).all()])


@bp.route('/reports/<int:report_id>')
def report(report_id):
    return jsonify(db.get_or_404(Report, report_id).to_dict(detailed=True))


@bp.route('/stats')
def stats():
    return jsonify(platform_stats())


@bp.route('/hotspots')
def hotspots():
    cfg = current_app.config
    return jsonify(get_hotspots(cfg['HOTSPOT_RADIUS_KM'], cfg['HOTSPOT_MIN_REPORTS']))


@bp.route('/alerts')
def alerts():
    """Pollution alerts near a point: /api/alerts?lat=19.09&lng=72.82&radius=10"""
    lat, lng = request.args.get('lat', type=float), request.args.get('lng', type=float)
    if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return jsonify({'error': 'lat and lng query parameters are required'}), 400
    radius = min(max(request.args.get('radius', 10, type=float), 0.5), 100)
    return jsonify(alerts_near(lat, lng, radius))
