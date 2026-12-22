import io
import os
import sys

import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app          # noqa: E402
from config import TestConfig       # noqa: E402
from extensions import db           # noqa: E402
from models import User, Report     # noqa: E402


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app
        db.session.remove()


@pytest.fixture()
def client(app):
    return app.test_client()


def make_user(name='Test User', email='user@example.com', role='citizen', password='Password@123'):
    u = User(name=name, email=email, role=role)
    u.set_password(password)
    db.session.add(u)
    db.session.commit()
    return u


def login(client, email='user@example.com', password='Password@123'):
    return client.post('/login', data={'email': email, 'password': password}, follow_redirects=True)


def png_bytes(color=(30, 120, 200), size=(64, 48), fmt='PNG'):
    buf = io.BytesIO()
    Image.new('RGB', size, color).save(buf, fmt)
    buf.seek(0)
    return buf


def add_report(user=None, lat=19.09, lng=72.82, severity='high', status='reported', title='Test report'):
    r = Report(title=title, waste_type='plastic', severity=severity, latitude=lat, longitude=lng,
               status=status, user_id=user.id if user else None)
    db.session.add(r)
    db.session.commit()
    return r
