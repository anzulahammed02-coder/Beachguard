"""Capture the README screenshots from a freshly seeded demo instance.

On your own machine (needs internet for fonts/map tiles):
    pip install playwright && playwright install chromium
    python scripts/take_screenshots.py

Fully offline (used to generate the bundled screenshots): set BG_OFFLINE_ASSETS to a folder that
contains `node_modules/` (bootstrap, bootstrap-icons, leaflet, leaflet.markercluster, chart.js,
leaflet-control-geocoder, @fontsource/nunito, @fontsource/barlow-condensed) and `land.geojson`.
Third-party CDN requests are then served locally and the map uses a stylised offline basemap.
"""
import json
import math
import mimetypes
import os
import re
import shutil
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright   # noqa: E402
from werkzeug.serving import make_server           # noqa: E402

from app import create_app                         # noqa: E402
from config import Config                          # noqa: E402
from extensions import db                          # noqa: E402
from models import Report                          # noqa: E402
from seed import seed_demo                         # noqa: E402

PORT = 5057
BASE = f'http://127.0.0.1:{PORT}'
OUT = ROOT / 'docs' / 'screenshots'
OFFLINE = os.environ.get('BG_OFFLINE_ASSETS')


# ----------------------------------------------------------------- offline mirror
if OFFLINE:
    from PIL import Image, ImageDraw
    ASSETS = Path(OFFLINE)
    NM = ASSETS / 'node_modules'
    SEA, LAND = (170, 211, 223), (242, 239, 233)
    _land = []
    for feat in json.loads((ASSETS / 'land.geojson').read_text())['features']:
        g = feat['geometry']
        polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for rings in polys:
            xs = [p[0] for p in rings[0]]
            ys = [p[1] for p in rings[0]]
            _land.append(((min(xs), min(ys), max(xs), max(ys)), rings))
    _tiles = {}

    def tile_png(z, x, y):
        key = (z, x, y)
        if key in _tiles:
            return _tiles[key]
        n = 2 ** z
        lon_w, lon_e = x / n * 360 - 180, (x + 1) / n * 360 - 180
        lat_n = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
        lat_s = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))

        def proj(lon, lat):
            lat = max(min(lat, 85.0511), -85.0511)
            px = ((lon + 180) / 360 * n - x) * 256
            py = ((1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n - y) * 256
            return px, py

        img = Image.new('RGB', (256, 256), SEA)
        d = ImageDraw.Draw(img)
        for (x0, y0, x1, y1), rings in _land:
            if x1 < lon_w or x0 > lon_e or y1 < lat_s or y0 > lat_n:
                continue
            for i, ring in enumerate(rings):
                d.polygon([proj(lo, la) for lo, la in ring], fill=LAND if i == 0 else SEA)
        import io
        buf = io.BytesIO()
        img.save(buf, 'PNG')
        _tiles[key] = buf.getvalue()
        return _tiles[key]

    def font_css():
        css = []
        for fam, slug, weights in (('Nunito', 'nunito', (400, 600, 700, 800, 900)),
                                   ('Barlow Condensed', 'barlow-condensed', (500, 600, 700, 800))):
            for w in weights:
                css.append(f"@font-face{{font-family:'{fam}';font-weight:{w};font-style:normal;"
                           f"src:url(https://fonts.gstatic.com/local/{slug}-latin-{w}-normal.woff2) format('woff2');}}")
        return '\n'.join(css)

    def local_response(url):
        u = urlparse(url)
        host, path = u.netloc, u.path
        if host == 'fonts.googleapis.com':
            return font_css().encode(), 'text/css'
        if host == 'fonts.gstatic.com':
            name = path.rsplit('/', 1)[-1]
            slug = 'nunito' if name.startswith('nunito') else 'barlow-condensed'
            return (NM / '@fontsource' / slug / 'files' / name).read_bytes(), 'font/woff2'
        if host.endswith('tile.openstreetmap.org'):
            z, x, y = map(int, re.findall(r'/(\d+)/(\d+)/(\d+)\.png', path)[0])
            return tile_png(z, x, y), 'image/png'
        m = re.match(r'^/(?:npm/)?(@?[^@/]+)(?:@[^/]+)?/(.*)$', path)
        if host in ('cdn.jsdelivr.net', 'unpkg.com') and m:
            pkg, rest = m.groups()
            if pkg == 'chart.js':
                rest = rest.replace('chart.umd.min.js', 'chart.umd.js')
            f = NM / pkg / rest
            if f.is_file():
                return f.read_bytes(), mimetypes.guess_type(str(f))[0] or 'application/octet-stream'
        return None

    def install_offline(ctx):
        def handler(route):
            url = route.request.url
            if url.startswith(BASE):
                return route.continue_()
            try:
                hit = local_response(url)
            except Exception:
                hit = None
            if hit:
                return route.fulfill(body=hit[0], content_type=hit[1])
            return route.abort()
        ctx.route('**/*', handler)


# ------------------------------------------------------------------------ helpers
def settle(page, full=False, extra=700):
    page.wait_for_load_state('networkidle')
    if full:                                    # trigger lazy images, then back to top
        h = page.evaluate('document.documentElement.scrollHeight')
        for y in range(0, h, 450):
            page.evaluate(f'window.scrollTo(0,{y})')
            page.wait_for_timeout(90)
        page.evaluate('window.scrollTo(0,0)')
    page.wait_for_timeout(extra)


def shot(page, name, full=False, extra=700):
    settle(page, full, extra)
    OUT.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(OUT / f'{name}.jpg'), type='jpeg', quality=88, full_page=full)
    print('  saved', name)


def login(page, email, password):
    page.goto(f'{BASE}/login')
    page.fill('input[name=email]', email)
    page.fill('input[name=password]', password)
    page.click('.auth-form button[type=submit]')
    page.wait_for_url('**/dashboard')


def main():
    tmp = Path(tempfile.mkdtemp(prefix='bg_shots_'))

    class ShotConfig(Config):
        SQLALCHEMY_DATABASE_URI = 'sqlite:///' + str(tmp / 'shots.db')

    app = create_app(ShotConfig)
    with app.app_context():
        seed_demo(reset=True)
        done = Report.query.filter(Report.status == 'cleaned', Report.verified.is_(True),
                                   Report.proof_note.isnot(None)).order_by(Report.id).first().id
        mine = Report.query.filter(Report.status == 'assigned', Report.volunteer.has(email='aarav@example.com')).first().id

    srv = make_server('127.0.0.1', PORT, app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--no-sandbox'])

        def ctx(**kw):
            c = browser.new_context(viewport={'width': 1440, 'height': 900}, **kw)
            if OFFLINE:
                install_offline(c)
            return c

        # ---- visitors -------------------------------------------------------
        c = ctx()
        page = c.new_page()
        page.goto(BASE + '/');                       shot(page, '01-home', full=True, extra=1800)
        page.goto(BASE + '/reports');                shot(page, '02-reports', full=True)
        page.goto(BASE + '/map')
        page.wait_for_selector('.marker-cluster, .leaflet-marker-icon', timeout=15000)
        shot(page, '03-map-india', extra=1500)
        page.goto(BASE + '/map?lat=19.0988&lng=72.8267&z=15')
        page.wait_for_selector('.leaflet-marker-icon', timeout=15000)
        page.click('#btn-hot')
        shot(page, '04-map-hotspot', extra=1500)
        page.goto(f'{BASE}/report/{done}');          shot(page, '06-report-detail', full=True, extra=1200)
        page.goto(BASE + '/alerts');                 shot(page, '08-alerts', full=True)
        page.goto(BASE + '/volunteers');             shot(page, '09-volunteers', full=True)
        page.goto(BASE + '/login');                  shot(page, '13-login')
        c.close()

        # ---- citizen: report form ------------------------------------------
        c = ctx(); page = c.new_page()
        login(page, 'ananya@example.com', 'Password@123')
        page.goto(BASE + '/report')
        page.fill('input[name=title]', 'Plastic bottles near the fishing jetty')
        page.fill('textarea[name=description]', 'Around 200 PET bottles and bags washed up after last night’s high tide.')
        page.select_option('select[name=waste_type]', 'plastic')
        page.select_option('select[name=severity]', 'high')
        page.fill('#latitude', '19.0988'); page.fill('#longitude', '72.8267')
        page.dispatch_event('#longitude', 'change')
        page.wait_for_timeout(1500)
        demo = next((ROOT / 'static' / 'uploads').glob('demo_before_1.jpg'))
        page.set_input_files('#img-input', str(demo))
        page.wait_for_selector('#img-preview-wrap', state='visible')
        shot(page, '05-report-form', full=True, extra=1200)
        c.close()

        # ---- volunteer ------------------------------------------------------
        c = ctx(); page = c.new_page()
        login(page, 'aarav@example.com', 'Password@123')
        shot(page, '10-dashboard', full=True)
        page.goto(f'{BASE}/report/{mine}');          shot(page, '07-volunteer-task', full=True, extra=1200)
        c.close()

        # ---- admin ----------------------------------------------------------
        c = ctx(); page = c.new_page()
        login(page, 'admin@beachguard.org', 'Admin@123')
        page.goto(BASE + '/admin/');                 shot(page, '11-admin-overview', full=True, extra=2200)
        page.goto(BASE + '/admin/reports');          shot(page, '12-admin-reports', full=True)
        c.close()

        # ---- mobile ---------------------------------------------------------
        c = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        if OFFLINE:
            install_offline(c)
        page = c.new_page()
        page.goto(BASE + '/');                       shot(page, '14-mobile-home', extra=1800)
        c.close()
        browser.close()

    srv.shutdown()
    for f in (ROOT / 'static' / 'uploads').glob('demo_*.jpg'):
        f.unlink()
    shutil.rmtree(tmp, ignore_errors=True)
    print('Done ->', OUT)


if __name__ == '__main__':
    main()
