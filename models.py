from datetime import datetime, timezone

from flask import url_for
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db


def utcnow():
    """Naive UTC timestamp (SQLite friendly, no deprecation warnings)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---- constants -------------------------------------------------------------
ROLE_CITIZEN, ROLE_VOLUNTEER, ROLE_ADMIN = 'citizen', 'volunteer', 'admin'
ROLES = (ROLE_CITIZEN, ROLE_VOLUNTEER, ROLE_ADMIN)

STATUS_REPORTED, STATUS_ASSIGNED, STATUS_CLEANED = 'reported', 'assigned', 'cleaned'
STATUS_LABELS = {STATUS_REPORTED: 'Pending', STATUS_ASSIGNED: 'Assigned', STATUS_CLEANED: 'Cleaned'}

SEVERITIES = ('low', 'medium', 'high')
SEVERITY_POINTS = {'low': 10, 'medium': 20, 'high': 30}
VERIFIED_BONUS = 10

WASTE_TYPES = {
    'plastic': 'Plastic', 'glass': 'Glass', 'metal': 'Metal / Cans',
    'fishing': 'Fishing gear / nets', 'organic': 'Organic', 'hazardous': 'Hazardous / chemical',
    'oil': 'Oil / tar', 'other': 'Other',
}

LEVELS = [(250, 'Ocean Hero'), (100, 'Shore Guardian'), (30, 'Beach Buddy'), (0, 'Rookie')]


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256))
    role = db.Column(db.String(20), default=ROLE_CITIZEN, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    reports = db.relationship('Report', foreign_keys='Report.user_id',
                              back_populates='reporter', lazy='dynamic')
    tasks = db.relationship('Report', foreign_keys='Report.assigned_to',
                            back_populates='volunteer', lazy='dynamic')

    # auth
    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return bool(self.password_hash) and check_password_hash(self.password_hash, pw)

    # roles
    @property
    def is_admin(self):
        return self.role == ROLE_ADMIN

    @property
    def is_volunteer(self):
        return self.role in (ROLE_VOLUNTEER, ROLE_ADMIN)

    # gamification
    @property
    def cleanups(self):
        return self.tasks.filter_by(status=STATUS_CLEANED).count()

    @property
    def points(self):
        return sum(r.points for r in self.tasks.filter_by(status=STATUS_CLEANED).all())

    @property
    def level(self):
        pts = self.points
        return next(name for threshold, name in LEVELS if pts >= threshold)

    @property
    def next_level(self):
        """(name, points_needed) of the next level, or None at the top."""
        pts = self.points
        for threshold, name in reversed(LEVELS):
            if pts < threshold:
                return name, threshold - pts
        return None

    @property
    def initial(self):
        return (self.name or '?')[:1].upper()


class Report(db.Model):
    __tablename__ = 'reports'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140))
    description = db.Column(db.Text)
    waste_type = db.Column(db.String(80), default='other')
    severity = db.Column(db.String(20), default='low', index=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    image_path = db.Column(db.String(200))          # relative to /static
    status = db.Column(db.String(30), default=STATUS_REPORTED, index=True)

    proof_path = db.Column(db.String(200))          # "after" photo uploaded by the volunteer
    proof_note = db.Column(db.String(500))
    verified = db.Column(db.Boolean, default=False)
    verified_at = db.Column(db.DateTime)

    assigned_to = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)
    assigned_at = db.Column(db.DateTime)
    cleaned_at = db.Column(db.DateTime)

    reporter = db.relationship('User', foreign_keys=[user_id], back_populates='reports')
    volunteer = db.relationship('User', foreign_keys=[assigned_to], back_populates='tasks')
    events = db.relationship('ReportEvent', back_populates='report',
                             cascade='all, delete-orphan', order_by='ReportEvent.created_at')

    # helpers -----------------------------------------------------------------
    @property
    def display_title(self):
        return self.title or f'{WASTE_TYPES.get(self.waste_type, "Waste")} report #{self.id}'

    @property
    def waste_label(self):
        return WASTE_TYPES.get(self.waste_type, (self.waste_type or 'Other').title())

    @property
    def status_label(self):
        return STATUS_LABELS.get(self.status, self.status)

    @property
    def is_open(self):
        return self.status != STATUS_CLEANED

    @property
    def points(self):
        base = SEVERITY_POINTS.get(self.severity, 10)
        return base + (VERIFIED_BONUS if self.verified else 0)

    @property
    def image_url(self):
        return url_for('static', filename=self.image_path) if self.image_path else None

    @property
    def proof_url(self):
        return url_for('static', filename=self.proof_path) if self.proof_path else None

    def to_dict(self, detailed=False):
        data = {
            'id': self.id,
            'title': self.display_title,
            'lat': self.latitude,
            'lng': self.longitude,
            'waste_type': self.waste_type,
            'waste_label': self.waste_label,
            'severity': self.severity,
            'status': self.status,
            'verified': bool(self.verified),
            'image_url': self.image_url,
            'url': url_for('reports.detail', report_id=self.id),
            'created_at': self.created_at.isoformat(),
        }
        if detailed:
            data.update({
                'description': self.description,
                'proof_url': self.proof_url,
                'proof_note': self.proof_note,
                'reporter': self.reporter.name if self.reporter else None,
                'volunteer': self.volunteer.name if self.volunteer else None,
                'assigned_at': self.assigned_at.isoformat() if self.assigned_at else None,
                'cleaned_at': self.cleaned_at.isoformat() if self.cleaned_at else None,
            })
        return data


class ReportEvent(db.Model):
    """Audit trail / timeline entry for a report."""
    __tablename__ = 'report_events'

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey('reports.id', ondelete='CASCADE'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    action = db.Column(db.String(30), nullable=False)   # reported, claimed, released, cleaned, verified, reopened
    note = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=utcnow)

    report = db.relationship('Report', back_populates='events')
    user = db.relationship('User')


def log_event(report, action, user=None, note=None, when=None):
    ev = ReportEvent(report=report, user=user, action=action, note=note, created_at=when or utcnow())
    db.session.add(ev)
    return ev
