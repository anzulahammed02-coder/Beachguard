<div align="center">

# 🌊 BeachGuard

### Smart beach-waste reporting, cleanup & verification platform

Citizens **report** polluted beaches · Volunteers **claim & clean** them · Admins **verify** the proof · Everyone sees it live on a **map**

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-2.3-000000?logo=flask)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)
![Leaflet](https://img.shields.io/badge/Leaflet-1.9-199900?logo=leaflet&logoColor=white)
![Tests](https://img.shields.io/badge/tests-28%20passing-4caf50)
![License](https://img.shields.io/badge/license-MIT-green)

<img src="docs/screenshots/01-home.jpg" alt="BeachGuard landing page" width="860">

</div>

---

## 📑 Table of contents

[Features](#-features) · [Screenshots](#-screenshots) · [How it works](#-how-it-works) · [Architecture](#-architecture) · [Data model](#-data-model) · [Quick start](#-quick-start) · [Configuration](#-configuration) · [Roles & permissions](#-roles--permissions) · [API](#-rest-api) · [Testing](#-testing) · [Deployment](#-deployment) · [Security](#-security) · [Roadmap](#-roadmap)

---

## ✨ Features

**For citizens**
- 📍 Report waste with **title, description, type, severity, photo and an exact GPS pin** (click-to-drop map picker with place search and "use my location")
- 🖼️ Drag-and-drop **image preview** before upload; images are validated and re-encoded server-side
- 📂 Personal **dashboard** with the status of every report you filed

**For volunteers**
- 🧹 **Claim** a cleanup (atomic — two people can never claim the same report)
- 📸 Upload an **"after" proof photo** + note to mark it cleaned; **release** a task you can't finish
- 🏅 **Points, levels & leaderboard** (Rookie → Beach Buddy → Shore Guardian → Ocean Hero)

**For admins**
- 📊 **Control center** with KPIs and Chart.js charts (reports/day, status, waste type, severity, average time-to-clean)
- ✅ **Verify** cleanups (bonus points) or **reject & re-open** with a reason
- 👥 User management (change roles) · 📥 **CSV export** of any filtered view

**For everyone**
- 🗺️ **Live map** — marker clustering, severity colours, satellite toggle, geocoder search, deep links (`/map?lat=..&lng=..&z=..`)
- 🔥 **Hotspot detection** — clusters of ≥ 3 open reports within 1.5 km are flagged automatically
- 🚨 **Pollution alerts** — high-severity open reports, plus a privacy-friendly **"check alerts near me"** (browser geolocation, never stored)
- 🔎 Searchable, filterable, paginated **report browser**; per-report **timeline** (audit trail), before/after photos and nearby open reports
- 🔌 Public **JSON API** · 📱 Fully responsive Bootstrap 5 UI

---

## 📸 Screenshots

> Captured from the bundled demo data (`flask --app app seed-demo --reset`). The map base layer in these captures is simplified because they were rendered offline; you'll see real OpenStreetMap tiles when you run the app online (or re-run `scripts/take_screenshots.py`).

<table>
<tr>
<td width="50%"><b>Live waste map</b> — clustering, severity markers<br><img src="docs/screenshots/03-map-india.jpg" alt="Live waste map"></td>
<td width="50%"><b>Hotspot detection</b> — red zone = ≥ 3 open reports nearby<br><img src="docs/screenshots/04-map-hotspot.jpg" alt="Hotspot map"></td>
</tr>
<tr>
<td><b>Browse &amp; filter reports</b><br><img src="docs/screenshots/02-reports.jpg" alt="Reports list"></td>
<td><b>Report form</b> — map picker + photo preview<br><img src="docs/screenshots/05-report-form.jpg" alt="Report form"></td>
</tr>
<tr>
<td><b>Report detail</b> — before / after proof, timeline<br><img src="docs/screenshots/06-report-detail.jpg" alt="Report detail"></td>
<td><b>Volunteer task</b> — upload proof, release task<br><img src="docs/screenshots/07-volunteer-task.jpg" alt="Volunteer task"></td>
</tr>
<tr>
<td><b>Pollution alerts &amp; hotspots</b><br><img src="docs/screenshots/08-alerts.jpg" alt="Alerts"></td>
<td><b>Volunteer leaderboard</b><br><img src="docs/screenshots/09-volunteers.jpg" alt="Leaderboard"></td>
</tr>
<tr>
<td><b>Volunteer dashboard</b><br><img src="docs/screenshots/10-dashboard.jpg" alt="Dashboard"></td>
<td><b>Admin control center</b><br><img src="docs/screenshots/11-admin-overview.jpg" alt="Admin overview"></td>
</tr>
<tr>
<td><b>Admin — manage reports</b><br><img src="docs/screenshots/12-admin-reports.jpg" alt="Admin reports"></td>
<td><b>Sign in</b> &nbsp;·&nbsp; <b>Mobile</b><br><img src="docs/screenshots/13-login.jpg" alt="Login" width="60%"> <img src="docs/screenshots/14-mobile-home.jpg" alt="Mobile" width="30%"></td>
</tr>
</table>

---

## 🔄 How it works

### End-to-end flow

```mermaid
sequenceDiagram
    autonumber
    actor C as Citizen
    actor V as Volunteer
    actor A as Admin
    participant App as BeachGuard (Flask)
    participant DB as Database

    C->>App: Submit report (photo, GPS pin, severity)
    App->>DB: Save report + timeline event
    App-->>V: Shows on live map, alerts & hotspots
    V->>App: Claim cleanup
    App->>DB: Atomic compare-and-set (Pending → Assigned)
    Note over V,App: A second volunteer is told it is already claimed
    V->>App: Upload "after" proof photo
    App->>DB: Status → Cleaned, points awarded
    A->>App: Review before / after photos
    alt Proof is good
        A->>App: Verify
        App->>DB: Verified + bonus points
    else Proof rejected
        A->>App: Re-open with reason
        App->>DB: Back to Pending
    end
```

### Report lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending: Citizen submits report
    Pending --> Assigned: Volunteer claims
    Assigned --> Pending: Volunteer releases
    Assigned --> Cleaned: Volunteer uploads proof photo
    Cleaned --> Verified: Admin verifies (+10 pts)
    Cleaned --> Pending: Admin rejects proof (re-open)
    Verified --> [*]
    Pending --> [*]: Owner / admin deletes
```

**Points:** low = 10 · medium = 20 · high = 30 per cleanup, **+10** when an admin verifies the proof.
**Levels:** Rookie → Beach Buddy (30) → Shore Guardian (100) → Ocean Hero (250).

---

## 🏗️ Architecture

```mermaid
flowchart TB
    subgraph Client["🌐 Browser"]
        UI["Jinja2 pages<br/>Bootstrap 5 · Leaflet · Chart.js"]
    end

    subgraph Flask["🐍 Flask application (create_app)"]
        direction TB
        BP["Blueprints<br/>main · auth · reports · admin · api"]
        SVC["services.py<br/>stats · hotspots · alerts · leaderboard"]
        UT["utils.py<br/>image validation · RBAC · geo helpers"]
        FM["forms.py<br/>Flask-WTF + CSRF"]
        MD["models.py<br/>SQLAlchemy ORM"]
        BP --> FM
        BP --> SVC
        BP --> UT
        SVC --> MD
        BP --> MD
    end

    subgraph Storage["💾 Storage"]
        DB[("SQLite / PostgreSQL")]
        FS[/"static/uploads<br/>(before & after photos)"/]
    end

    OSM["🗺️ OpenStreetMap tiles"]

    UI -- "HTTP / JSON" --> BP
    MD --> DB
    UT --> FS
    UI -. "map tiles" .-> OSM
```

<details>
<summary><b>📁 Project structure</b></summary>

```text
beachguard/
├── app.py                  # create_app() factory, error handlers, CLI commands
├── wsgi.py                 # production entry point  (gunicorn wsgi:app)
├── config.py               # Config / TestConfig (reads .env)
├── extensions.py           # db, login_manager, csrf instances
├── models.py               # User, Report, ReportEvent + points/levels logic
├── forms.py                # Flask-WTF forms & validation
├── services.py             # stats, hotspots, alerts, leaderboard, report filtering
├── utils.py                # image validation (Pillow), RBAC decorator, geo helpers
├── seed.py                 # realistic demo data
├── routes/
│   ├── main.py             # /, /map, /alerts, /volunteers, /dashboard
│   ├── auth.py             # /register, /login, /logout
│   ├── reports.py          # /reports, /report, claim · release · complete · delete
│   ├── admin.py            # /admin, verify · reopen · users · CSV export
│   └── api.py              # /api/*
├── templates/              # Jinja2 (base, macros, pages, admin/, auth/)
├── static/
│   ├── css/main.css        # theme + components
│   ├── images/             # hero & illustration
│   └── uploads/            # user photos (git-ignored)
├── tests/                  # pytest suite (28 tests)
├── scripts/take_screenshots.py   # regenerates docs/screenshots with Playwright
└── docs/                   # screenshots + diagram sources (.mmd/.png)
```
</details>

---

## 🗃️ Data model

```mermaid
erDiagram
    USERS ||--o{ REPORTS : "reports (user_id)"
    USERS ||--o{ REPORTS : "cleans (assigned_to)"
    REPORTS ||--o{ REPORT_EVENTS : "timeline"
    USERS ||--o{ REPORT_EVENTS : "performs"

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role "citizen | volunteer | admin"
        datetime created_at
    }
    REPORTS {
        int id PK
        string title
        text description
        string waste_type
        string severity "low | medium | high"
        float latitude
        float longitude
        string image_path
        string status "reported | assigned | cleaned"
        string proof_path
        string proof_note
        bool verified
        int user_id FK
        int assigned_to FK
        datetime created_at
        datetime assigned_at
        datetime cleaned_at
        datetime verified_at
    }
    REPORT_EVENTS {
        int id PK
        int report_id FK
        int user_id FK
        string action
        string note
        datetime created_at
    }
```

---

## 🚀 Quick start

**Requirements:** Python **3.9+** and Git. *(Windows: tick **"Add python.exe to PATH"** in the installer.)*

```bash
git clone https://github.com/<your-username>/beachguard.git
cd beachguard
```

<table>
<tr><th>Windows (PowerShell)</th><th>macOS / Linux</th></tr>
<tr><td>

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
flask --app app seed-demo --reset
python app.py
```

</td><td>

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
flask --app app seed-demo --reset
python app.py
```

</td></tr>
</table>

Open **http://127.0.0.1:5000** 🎉

> **PowerShell says "running scripts is disabled"?** Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again.
> **Upgrading from v1?** The schema changed — delete the old `app.db` first (or run `seed-demo --reset`).
> The database and `static/uploads/` folder are created automatically on first run.

### Demo accounts (created by `seed-demo`)

| Role | Email | Password |
|---|---|---|
| 🛡️ Admin | `admin@beachguard.org` | `Admin@123` |
| 🧹 Volunteer | `aarav@example.com` | `Password@123` |
| 📝 Citizen | `ananya@example.com` | `Password@123` |

> ⚠️ Demo credentials are for local use only. Never seed demo data in production.

### Start with an empty database instead

```bash
flask --app app create-admin --email you@example.com --name "Your Name"
```

Everyone else can self-register as **Citizen** or **Volunteer**; admins promote users from **Admin → Users**.

---

## ⚙️ Configuration

Settings are read from environment variables / `.env` (see [`.env.example`](.env.example)).

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | dev placeholder | **Set a long random value in production** (sessions & CSRF) |
| `DATABASE_URL` | `sqlite:///app.db` | Any SQLAlchemy URL, e.g. PostgreSQL |
| `MAX_CONTENT_LENGTH` | `5242880` | Max upload size in bytes (5 MB) |
| `FLASK_DEBUG` | `1` | Use `0` in production |

Tunables in `config.py`: `HOTSPOT_RADIUS_KM` (1.5), `HOTSPOT_MIN_REPORTS` (3), `REPORTS_PER_PAGE` (9).

---

## 🔐 Roles & permissions

| Action | Visitor | Citizen | Volunteer | Admin |
|---|:--:|:--:|:--:|:--:|
| Browse reports, map, alerts, leaderboard | ✅ | ✅ | ✅ | ✅ |
| Submit a report | – | ✅ | ✅ | ✅ |
| Claim / release / complete a cleanup | – | – | ✅ | ✅ (claim, release) |
| Delete own report (while still pending) | – | ✅ | ✅ | ✅ |
| Verify / reject proof, delete any report | – | – | – | ✅ |
| Manage users, export CSV, admin charts | – | – | – | ✅ |

New accounts can only choose *Citizen* or *Volunteer*; nobody can self-register as admin.

---

## 🔌 REST API

Read-only JSON, no authentication required.

| Endpoint | Description |
|---|---|
| `GET /api/reports` | All reports. Filters: `status`, `severity`, `type`, `q`, `sort` (`new`/`old`/`severity`) |
| `GET /api/reports/<id>` | One report with description, proof photo, reporter, volunteer |
| `GET /api/stats` | Platform totals |
| `GET /api/hotspots` | Detected pollution hotspots |
| `GET /api/alerts?lat=&lng=&radius=` | Open high/medium reports + hotspots near a point (`radius` km, default 10, max 100) |

```jsonc
// GET /api/stats
{ "total": 26, "cleaned": 12, "pending": 10, "assigned": 4, "volunteers": 5, "high_open": 5, "rate": 46 }

// GET /api/reports/5
{
  "id": 5, "title": "Plastic cleared near Tulip Star side",
  "lat": 19.098181, "lng": 72.824923,
  "waste_type": "plastic", "waste_label": "Plastic", "severity": "medium",
  "status": "cleaned", "verified": true,
  "image_url": "/static/uploads/….jpg", "proof_url": "/static/uploads/….jpg",
  "reporter": "Diya Nair", "volunteer": "Diya Nair",
  "created_at": "2026-12-04T06:05:59", "cleaned_at": "2026-12-05T22:05:59", "url": "/report/5"
}
```

---

## 🧪 Testing

```bash
pip install -r requirements-dev.txt
pytest -q          # 28 tests
```

The suite covers registration/login, open-redirect protection, image validation, the full **report → claim → proof → verify → re-open** workflow, race-safe claiming, permission checks (403s), admin pages, CSV formula-injection protection, API filters, hotspot detection and the demo seeder.

**Regenerate the README screenshots** (uses Playwright + a freshly seeded temporary database):

```bash
pip install playwright && playwright install chromium
python scripts/take_screenshots.py
```

---

## ☁️ Deployment

```bash
pip install -r requirements.txt
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export FLASK_DEBUG=0
gunicorn -w 3 -b 0.0.0.0:8000 wsgi:app
```

- Put Nginx/Caddy in front and serve `static/` directly; terminate HTTPS there.
- For more than one worker/instance use **PostgreSQL** (`DATABASE_URL`) and shared storage for `static/uploads/`.
- **Don't** run `seed-demo` in production — create your admin with `create-admin`.

---

## 🛡️ Security

CSRF protection on every form and action (POST-only state changes) · password hashing (Werkzeug) · role-based access control · uploads verified with Pillow, re-encoded to JPEG with random filenames, size-limited · open-redirect-safe `next` handling · output escaping in map popups · CSV export neutralises spreadsheet formulas · atomic claim to prevent double assignment.

---

## 🗺️ Roadmap

- [ ] E-mail / SMS / push notifications for new high-severity reports
- [ ] Rate limiting & CAPTCHA on public forms
- [ ] Database migrations (Flask-Migrate) and Docker image
- [ ] Team cleanup events with sign-ups
- [ ] Reverse-geocoding to show beach names automatically
- [ ] Multi-language UI (i18n)

---

## 🤝 Contributing

1. Fork the repo and create a branch: `git checkout -b feature/my-feature`
2. Make your changes and add tests; run `pytest -q`
3. Commit, push and open a Pull Request

## 📄 License

Released under the [MIT License](LICENSE).

<div align="center"><sub>Built with ❤️ for cleaner coastlines · Save Beaches. Save Life. 🌍</sub></div>
