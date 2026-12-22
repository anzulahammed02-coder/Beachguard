import io

import pytest

from extensions import db
from models import Report, User
from services import get_hotspots
from utils import safe_next
from conftest import add_report, login, make_user, png_bytes


# ---------------------------------------------------------------- public pages
@pytest.mark.parametrize('url', ['/', '/reports', '/map', '/alerts', '/volunteers', '/login', '/register',
                                 '/api/stats', '/api/reports', '/api/hotspots'])
def test_public_pages_load(client, url):
    assert client.get(url).status_code == 200


def test_404_page(client):
    assert client.get('/nope').status_code == 404


# ------------------------------------------------------------------------ auth
def test_register_login_logout(client):
    r = client.post('/register', data={'name': 'Asha Rao', 'email': 'Asha@Example.com', 'password': 'Password@123',
                                       'confirm': 'Password@123', 'role': 'volunteer'}, follow_redirects=True)
    assert b'Welcome to BeachGuard' in r.data
    user = User.query.filter_by(email='asha@example.com').first()      # stored lower-case
    assert user and user.role == 'volunteer' and user.password_hash != 'Password@123'
    assert client.post('/logout', follow_redirects=True).status_code == 200
    assert b'Sign in' in client.get('/').data


def test_register_rejects_duplicate_and_weak(client):
    make_user(email='dup@example.com')
    r = client.post('/register', data={'name': 'X Y', 'email': 'dup@example.com', 'password': 'Password@123',
                                       'confirm': 'Password@123', 'role': 'citizen'})
    assert b'already exists' in r.data
    r = client.post('/register', data={'name': 'X Y', 'email': 'new@example.com', 'password': 'short',
                                       'confirm': 'short', 'role': 'citizen'})
    assert b'8' in r.data and User.query.filter_by(email='new@example.com').first() is None


def test_register_cannot_self_assign_admin(client):
    client.post('/register', data={'name': 'Evil Bob', 'email': 'evil@example.com', 'password': 'Password@123',
                                   'confirm': 'Password@123', 'role': 'admin'})
    assert User.query.filter_by(email='evil@example.com').first() is None


def test_login_wrong_password(client):
    make_user()
    r = login(client, password='wrong')
    assert b'Invalid email or password' in r.data


def test_login_next_is_safe(client):
    assert safe_next('/reports', '/x') == '/reports'
    assert safe_next('//evil.com', '/x') == '/x'
    assert safe_next('https://evil.com', '/x') == '/x'
    make_user()
    r = client.post('/login?next=//evil.com', data={'email': 'user@example.com', 'password': 'Password@123'})
    assert r.status_code == 302 and 'evil.com' not in r.headers['Location']


def test_report_requires_login(client):
    r = client.get('/report')
    assert r.status_code == 302 and '/login' in r.headers['Location']


# --------------------------------------------------------------------- reports
def _post_report(client, **over):
    data = {'title': 'Bottles', 'description': 'Lots', 'waste_type': 'plastic', 'severity': 'high',
            'latitude': '19.09', 'longitude': '72.82', 'image': (png_bytes(), 'photo.png')}
    data.update(over)
    return client.post('/report', data=data, content_type='multipart/form-data', follow_redirects=True)


def test_create_report_with_image(client, app):
    make_user()
    login(client)
    r = _post_report(client)
    assert b'Report submitted' in r.data
    rep = Report.query.one()
    assert rep.image_path.startswith('uploads/') and rep.image_path.endswith('.jpg')
    assert rep.events[0].action == 'reported'
    assert client.get(f'/report/{rep.id}').status_code == 200


def test_report_rejects_fake_image_and_bad_coords(client):
    make_user()
    login(client)
    r = _post_report(client, image=(io.BytesIO(b'not an image'), 'evil.jpg'))
    assert b'not a valid image' in r.data and Report.query.count() == 0
    r = _post_report(client, latitude='123')
    assert b'between -90 and 90' in r.data and Report.query.count() == 0
    r = _post_report(client, image=(io.BytesIO(b'x'), 'script.php'))
    assert Report.query.count() == 0


# ------------------------------------------------------------------- workflow
def test_full_cleanup_workflow(client):
    citizen = make_user('Cit', 'cit@example.com')
    vol1 = make_user('Vol One', 'v1@example.com', 'volunteer')
    make_user('Vol Two', 'v2@example.com', 'volunteer')
    make_user('Admin', 'admin@example.com', 'admin')
    report = add_report(citizen, severity='high')
    rid = report.id

    # a citizen can't claim
    login(client, 'cit@example.com')
    assert client.post(f'/report/{rid}/claim').status_code == 403
    client.post('/logout')

    # volunteer 1 claims; volunteer 2 is too late
    login(client, 'v1@example.com')
    assert b'claimed this cleanup' in client.post(f'/report/{rid}/claim', follow_redirects=True).data
    assert db.session.get(Report, rid).status == 'assigned'
    client.post('/logout')
    login(client, 'v2@example.com')
    assert b'already claimed' in client.post(f'/report/{rid}/claim', follow_redirects=True).data
    # ...and v2 can't complete someone else's task
    r = client.post(f'/report/{rid}/complete', data={'proof': (png_bytes(), 'p.png')},
                    content_type='multipart/form-data', follow_redirects=True)
    assert b'Only the assigned volunteer' in r.data
    client.post('/logout')

    # v1 must attach proof
    login(client, 'v1@example.com')
    r = client.post(f'/report/{rid}/complete', data={'note': 'done'}, content_type='multipart/form-data', follow_redirects=True)
    assert b'proof' in r.data.lower() and db.session.get(Report, rid).status == 'assigned'
    r = client.post(f'/report/{rid}/complete', data={'proof': (png_bytes((10, 200, 10)), 'after.png'), 'note': '12 bags'},
                    content_type='multipart/form-data', follow_redirects=True)
    assert b'Cleanup recorded' in r.data
    rep = db.session.get(Report, rid)
    assert rep.status == 'cleaned' and rep.proof_path and rep.cleaned_at and not rep.verified
    assert vol1.points == 30
    client.post('/logout')

    # admin verifies -> bonus points
    login(client, 'admin@example.com')
    assert b'verified' in client.post(f'/admin/report/{rid}/verify', follow_redirects=True).data.lower()
    assert db.session.get(Report, rid).verified and db.session.get(User, vol1.id).points == 40
    assert [e.action for e in db.session.get(Report, rid).events] == ['claimed', 'cleaned', 'verified']   # helper inserts the report directly

    # admin rejects proof -> back in the pool
    client.post(f'/admin/report/{rid}/reopen', data={'note': 'blurry'}, follow_redirects=True)
    rep = db.session.get(Report, rid)
    assert rep.status == 'reported' and rep.proof_path is None and rep.assigned_to is None and not rep.verified


def test_release_task(client):
    vol = make_user('Vol', 'v@example.com', 'volunteer')
    rep = add_report(make_user())
    login(client, 'v@example.com')
    client.post(f'/report/{rep.id}/claim')
    client.post(f'/report/{rep.id}/release')
    assert db.session.get(Report, rep.id).status == 'reported'


def test_delete_permissions(client):
    owner = make_user('Owner', 'o@example.com')
    make_user('Other', 'x@example.com')
    rep = add_report(owner)
    login(client, 'x@example.com')
    client.post(f'/report/{rep.id}/delete')
    assert Report.query.count() == 1                       # not the owner -> refused
    client.post('/logout')
    login(client, 'o@example.com')
    client.post(f'/report/{rep.id}/delete')
    assert Report.query.count() == 0                       # owner may delete a pending report


# ----------------------------------------------------------------------- admin
def test_admin_area_is_protected(client):
    for url in ('/admin/', '/admin/reports', '/admin/users', '/admin/export.csv'):
        assert client.get(url).status_code == 302                 # anonymous -> login
    make_user()
    login(client)
    for url in ('/admin/', '/admin/reports', '/admin/users', '/admin/export.csv'):
        assert client.get(url).status_code == 403                 # logged in, not admin


def test_admin_pages_and_csv(client):
    admin = make_user('Admin', 'admin@example.com', 'admin')
    add_report(admin, title='=HYPERLINK("http://evil")')
    login(client, 'admin@example.com')
    for url in ('/admin/', '/admin/reports', '/admin/users', '/dashboard', '/alerts', '/volunteers'):
        assert client.get(url).status_code == 200, url
    csv_text = client.get('/admin/export.csv').data.decode()
    assert 'id,title' in csv_text and "'=HYPERLINK" in csv_text        # formula injection neutralised


def test_admin_role_management(client):
    admin = make_user('Admin', 'admin@example.com', 'admin')
    user = make_user('Bob Smith', 'bob@example.com')
    login(client, 'admin@example.com')
    client.post(f'/admin/users/{user.id}/role', data={'role': 'volunteer'})
    assert db.session.get(User, user.id).role == 'volunteer'
    client.post(f'/admin/users/{admin.id}/role', data={'role': 'citizen'})
    assert db.session.get(User, admin.id).role == 'admin'      # can't demote yourself
    client.post(f'/admin/users/{user.id}/role', data={'role': 'superuser'})
    assert db.session.get(User, user.id).role == 'volunteer'   # invalid role ignored


# ------------------------------------------------------------------- API/alerts
def test_api_filters_and_alerts(client):
    u = make_user()
    add_report(u, 19.0988, 72.8267, 'high', title='Juhu high')
    add_report(u, 19.1000, 72.8270, 'low', title='Juhu low')
    add_report(u, 13.05, 80.28, 'high', title='Chennai high')
    assert len(client.get('/api/reports').get_json()) == 3
    assert len(client.get('/api/reports?severity=high').get_json()) == 2
    assert len(client.get('/api/reports?q=chennai').get_json()) == 1
    assert client.get('/api/alerts').status_code == 400
    near = client.get('/api/alerts?lat=19.09&lng=72.82&radius=10').get_json()
    assert [x['title'] for x in near['reports']] == ['Juhu high']
    assert client.get('/api/stats').get_json()['total'] == 3


def test_hotspot_detection(app):
    u = make_user()
    for i in range(3):
        add_report(u, 19.0988 + i * 0.002, 72.8267, 'medium')
    add_report(u, 13.05, 80.28)                      # far away, alone
    spots = get_hotspots(1.5, 3)
    assert len(spots) == 1 and spots[0]['count'] == 3


def test_seed_demo(app):
    from seed import seed_demo
    seed_demo(reset=True)
    assert User.query.count() >= 10 and Report.query.count() >= 20
    assert Report.query.filter_by(status='cleaned', verified=True).count() > 5
