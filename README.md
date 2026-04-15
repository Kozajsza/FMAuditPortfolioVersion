# Waste Audit Tool

A production Django web application that guides waste-management auditors through a structured, repeatable assessment workflow and generates detailed contamination reports for each customer site.

> **Status:** In production — deployed on a local NAS server and actively used by real auditors.

---

## Problem

Manual waste auditing is time-consuming, inconsistent, and hard to compare across sites or time periods. Auditors need a standardised way to:

- Record every bag/bin, its weight, and its contents
- Capture before/after photos of each container
- Calculate contamination rates per stream (DMR, General Waste, Cardboard, etc.)
- Produce a professional, printable report for the client

Spreadsheets don't enforce workflow steps, don't capture photos, and produce no automatic analysis.

---

## Solution

A guided web application that walks auditors through each step of the process — one container at a time — then aggregates the results into a full contamination report with charts and material-type breakdowns.

---

## Features

| Feature | Detail |
|---|---|
| **Audit management** | Create audits by customer, date, and auditor; edit or delete at any time |
| **Guided container entry** | Step-by-step workflow: choose type → enter weight → capture photos → record contents |
| **Webcam photo capture** | In-browser webcam integration captures pre-open and post-open container photos (WebP) |
| **Auto thumbnail generation** | django-imagekit resizes uploads to 800×800 JPEG @ 50% quality automatically |
| **15-category material breakdown** | Paper, Cardboard, Cans, PET, Glass, Flexible Plastics, Food/Coffee, Textiles, and more |
| **Smart weight counter** | Real-time JS panel shows assigned vs. remaining weight as data is entered |
| **Stream-specific contamination rules** | Per-stream logic (DMR, GW, Cardboard, Coffee/Food, Single Stream) determines what is a contaminant |
| **Contamination report** | Printable A4 report with overview stats, per-stream charts (ApexCharts), and per-container detail pages |
| **Excel export** | One-click pandas-powered `.xlsx` export of all container data for an audit |
| **Password-protected admin actions** | Edit/delete audits protected by SHA-256 client-side password verification |
| **Docker deployment** | Dockerfile + docker-compose for consistent local/NAS deployment |

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3.9+, Django 4.2 |
| **Frontend** | Tailwind CSS (django-tailwind), Flowbite components, ApexCharts |
| **Database** | SQLite (development & production NAS) |
| **Static files** | WhiteNoise |
| **Image processing** | django-imagekit, Pillow |
| **Data export** | pandas, openpyxl |
| **Deployment** | Docker, Gunicorn, ngrok (for remote access) |
| **Build tools** | Node.js, npm, PostCSS |

---

## Data Flow

```
Auditor opens app
    │
    ▼
Create Audit  (customer + date + auditor)
    │
    ▼
Add Container  (type: Bag/Bin  ·  stream: DMR / GW / Cardboard / …)
    │  ├─ take pre-open photo (webcam → WebP)
    │  ├─ enter total weight (grams)
    │  └─ take post-open photo (webcam → WebP)
    │
    ▼
Record Material Weights  (up to 15 categories)
    │  44 g auto-added to Flexible Plastics (bag tare)
    │  remainder auto-allocated to Other Waste
    │
    ▼
Repeat for every container  (typically 4–20 per audit)
    │
    ▼
Review (auditcheck)  →  Edit / Delete individual containers
    │
    ▼
Generate Report  (auditsummary)
    │  ├─ per-container contamination %
    │  ├─ stream-level breakdown & charts
    │  ├─ overall contamination %
    │  └─ GW recycling potential
    │
    ▼
Export Excel  (optional)
```

---

## Waste Streams

| Stream | Code | Contamination rule |
|---|---|---|
| Dry Mixed Recycling | DMR | Any of: Textiles, Food, Glass, Paper Cups, Paper Towels, Compostables, Haz Waste, Flexible Plastics, Other Waste |
| General Waste | GW | Haz Waste + Other Waste only |
| Coffee / Food Waste | Coffee or Food | Everything except Food or Coffee |
| Cardboard | Cardboard | Everything except Cardboard |
| Single Stream | Single Stream | All materials except the dominant (heaviest) type |

---

## Screenshots

> Screenshots to be added to [`docs/screenshots/`](docs/screenshots/)

---

## Local Setup

### Prerequisites

- Python 3.9+
- Node.js 18+ and npm
- Git

### Steps

```bash
# 1. Clone
git clone <repo-url>
cd FMAudit

# 2. Virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Python dependencies
pip install -r requirements.txt

# 4. Node dependencies + Tailwind CSS build
cd theme/static_src
npm install
npm run build
cd ../..

# 5. Environment variables
cp .env.example .env
# Edit .env — set DJANGO_SECRET_KEY and ADMIN_ACTION_PASSWORD at minimum

# 6. Database migrations
python manage.py migrate

# 7. (Optional) Seed fake demo data
python manage.py seed_sample_data --clear --count 10

# 8. Run
python manage.py runserver
```

Visit [http://127.0.0.1:8000](http://127.0.0.1:8000)

### Docker

```bash
cp .env.example .env
# Fill in .env
docker-compose up --build
```

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `DJANGO_SECRET_KEY` | Django secret key | insecure placeholder |
| `DJANGO_DEBUG` | Enable debug mode (`True`/`False`) | `True` |
| `ALLOWED_HOSTS` | Comma-separated allowed hostnames | `127.0.0.1` |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated trusted origins (with scheme) | `https://127.0.0.1` |
| `ADMIN_ACTION_PASSWORD` | Password for edit/delete admin actions | *(empty)* |
| `NPM_BIN_PATH` | Absolute path to npm (if not on PATH) | `npm` |

---

## Project Structure

```
FMAudit/
├── FMAudit/              # Django project config (settings, urls, wsgi)
│   └── media/            # Uploaded audit photos — gitignored, backed up separately
├── FMAuditor/            # Main application
│   ├── migrations/       # 5 migrations (2023–2025)
│   ├── management/
│   │   └── commands/
│   │       └── seed_sample_data.py   # Demo data generator
│   ├── templatetags/
│   │   └── custom_filters.py         # divide, humanize, get_item
│   ├── admin.py
│   ├── forms.py          # AuditForm, ContainerForm, AuditOutputForm
│   ├── models.py         # Audit, Container, AuditOutput
│   ├── urls.py           # 17 URL patterns
│   └── views.py          # ~300 LOC, all function-based views
├── theme/                # Tailwind CSS theme app
│   ├── static/
│   │   ├── css/          # Compiled CSS — gitignored
│   │   ├── fonts/        # Larsseit font (woff/woff2)
│   │   └── images/       # Container type / stream icons
│   ├── static_src/       # Tailwind source
│   └── templates/        # 12 HTML templates
├── docs/
│   └── screenshots/      # Add screenshots here
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Dockerfile
├── manage.py
└── requirements.txt
```

---

## Notes

- Audit photos are stored in `FMAudit/media/` which is gitignored (large binary files, backed up separately on the NAS).
- The SQLite database (`db.sqlite3`) is gitignored. For a new deployment run `migrate` and optionally `seed_sample_data`.
- `DJANGO_DEBUG=False` **must** be set in any internet-facing deployment along with a strong `DJANGO_SECRET_KEY`.
- `gptanalyse.py` is a non-functional stub for a future AI integration (see Future Plans).

---

## Future Plans

An AI-enhanced version is planned as a separate portfolio project. Potential enhancements include:

- **Photo analysis** — classify waste material types directly from container images using a vision model (GPT-4o Vision or a fine-tuned ResNet)
- **Auto-categorisation** — suggest material weight breakdown from photo analysis, reducing manual data entry
- **NLP report generation** — generate natural-language audit summaries and improvement recommendations
- **Benchmarking** — compare contamination rates across customers, streams, and time periods
- **Anomaly detection** — flag unusually high contamination or unexpected material appearances

---

## Author

Built by **Mateusz Kozinski** — portfolio project demonstrating Django, production deployment, and domain expertise in waste management workflows.
