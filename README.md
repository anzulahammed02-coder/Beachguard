# 🌊 BeachGuard — Beach Waste Reporting System

A citizen-powered web platform to **report, track, and clean beach waste** in real time.


---

## ✨ Features
- 📍 Report waste with GPS location, photo & severity level
- 🗺️ Live interactive map (satellite view, filters, custom markers)
- 🧹 Volunteer cleanup tracking with Pending / Assigned / Cleaned status
- 📊 Real-time stats — total reports, cleaned areas, active volunteers
- 🔌 REST API endpoint for waste report data

---

## 🛠️ Tech Stack
`Python` `Flask` `SQLAlchemy` `SQLite` `Jinja2` `Bootstrap 5` `Leaflet.js` `WTForms`

---

## 🚀 Getting Started

```bash
# 1. Clone the repo
git clone https://github.com/your-username/beachguard.git
cd beachguard

# 2. Create & activate virtual environment
python -m venv venv
venv\Scripts\Activate.ps1        # Windows
source venv/bin/activate          # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment
copy .env.example .env            # Windows
cp .env.example .env              # macOS / Linux

# 5. Run
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

> The database and upload folder are created automatically on first run.

---

## 📁 Project Structure
```
beachguard/
├── app.py              # Routes & app factory
├── models.py           # Database models
├── forms.py            # Form definitions
├── config.py           # Configuration
├── requirements.txt    # Dependencies
├── static/images/      # Hero & illustration images
├── static/uploads/     # User-uploaded photos
└── templates/          # HTML templates (base, index, report, map)
```

---

## 🔌 API
```
GET /api/reports   →  Returns all waste reports as JSON
```

---

## 📄 License
MIT © 2026 BeachGuard Initiative
