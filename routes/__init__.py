from .main import bp as main_bp
from .auth import bp as auth_bp
from .reports import bp as reports_bp
from .admin import bp as admin_bp
from .api import bp as api_bp

ALL_BLUEPRINTS = (main_bp, auth_bp, reports_bp, admin_bp, api_bp)
