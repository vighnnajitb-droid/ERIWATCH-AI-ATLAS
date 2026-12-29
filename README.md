# ERIWATCH AI

**Environmental Intelligence & Water Resource Management Platform**  
*Observe. Understand. Predict. Protect.*

**Hackathon:** BEACHHACK Season 08 — **Track 06: Earth Systems**  
*Water, land, weather, food, and everything living off them.*

---

## Overview

ERIWATCH AI is a full-stack environmental intelligence and decision-support platform designed to monitor lakes, ponds, reservoirs, wetlands, and traditional irrigation tanks (*eris*). Rather than presenting a static dashboard, it integrates:

- **Sentinel-2-structured satellite processing** (NDWI, MNDWI, SCL cloud/shadow masking, Otsu thresholding, before/after comparison).
- **Multi-temporal change detection** with seasonal baseline comparison and cloud-reliability weighting.
- **Persistent Water-Body Digital Twins** combining geographic boundaries, 24-month observation histories, rainfall records, anomalies, forecasts, health indices, alerts, inspections, and citizen observations.
- **Modular AI/ML Engine** (Isolation Forest anomaly detection, experimental Random Forest/XGBoost water-spread forecasting with holdout MAE/RMSE, boundary screening, spectral water-quality proxies, configurable Water-Body Health Index).
- **Explainable Tool-Calling AI Water Intelligence Agent** that retrieves real stored database records through an auditable tool trace and generates evidence-backed investigation reports with explicit uncertainty statements and Markdown/JSON export.
- **Community Intelligence & Authority Operations Portal** with photo upload validation, duplicate flagging, moderation workflow, RBAC authentication, inspection assignments, model version registry, and audit logging.

> **Data Transparency Notice:** The out-of-the-box dataset covers **8 real Tamil Nadu water bodies** with real approximate coordinates and boundaries, populated with a clearly labeled **demonstration time series** and **synthetic Sentinel-2-structured test rasters (`.npz`)** so every analytical pipeline runs end-to-end without external API keys. All UI screens display explicit provenance and uncertainty banners.

---

## Tech Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Leaflet, Recharts, Lucide Icons
- **Backend:** Python 3.11–3.14, FastAPI, Pydantic v2, SQLAlchemy 2.0
- **Database:** Zero-config SQLite out of the box + full **PostgreSQL + PostGIS** schema (`backend/sql/postgis_schema.sql`) and `docker-compose.yml`
- **Geospatial & ML:** NumPy, SciPy, Pandas, Shapely, Scikit-learn, Pillow (optional: Rasterio, GeoPandas, XGBoost, SHAP)
- **Testing:** Pytest, FastAPI TestClient, TypeScript strict build (`tsc -b && vite build`)

---

## Quick Start (Windows PowerShell)

### 1. Backend Setup & Run

```powershell
cd C:\Users\vighn_kfsx28q\.gemini\antigravity\scratch\eriwatch-ai\backend

# Activate virtual environment (already created, or recreate with uv/python -m venv .venv)
.\.venv\Scripts\Activate.ps1

# If installing fresh:
# uv pip install -r requirements.txt

# Run the FastAPI server (auto-creates SQLite DB, seeds 8 Tamil Nadu sites + test rasters)
uvicorn app.main:app --reload --port 8000
```

API interactive docs (Swagger UI): http://127.0.0.1:8000/docs

### 2. Frontend Setup & Run

Open a second PowerShell terminal:

```powershell
cd C:\Users\vighn_kfsx28q\.gemini\antigravity\scratch\eriwatch-ai\frontend

# If installing fresh:
# npm install

npm run dev
```

Open http://localhost:5173 in your browser. The Vite dev server proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

### 3. Optional PostgreSQL + PostGIS Mode

```powershell
cd C:\Users\vighn_kfsx28q\.gemini\antigravity\scratch\eriwatch-ai
docker compose up -d
```

Set `DATABASE_URL=postgresql+psycopg2://eriwatch:eriwatch_dev_change_me@localhost:5432/eriwatch` in `.env` (see `.env.example`).

---

## Demo Accounts (Authority Portal)

| Role | Email | Password |
| :--- | :--- | :--- |
| **Authority (Admin)** | `authority@eriwatch.local` | `Authority@2026` |
| **Analyst** | `analyst@eriwatch.local` | `Analyst@2026` |
| **Community** | `citizen@eriwatch.local` | `Citizen@2026` |

---

## Running Tests

```powershell
cd C:\Users\vighn_kfsx28q\.gemini\antigravity\scratch\eriwatch-ai\backend
.\.venv\Scripts\pytest.exe -v tests/test_intelligence.py
```

Frontend build verification:

```powershell
cd C:\Users\vighn_kfsx28q\.gemini\antigravity\scratch\eriwatch-ai\frontend
npm run build
```

---

## Documentation Index

- [ARCHITECTURE.md](./ARCHITECTURE.md) — System design and modular AI/ML pipeline
- [docs/API.md](./docs/API.md) — Complete REST API reference
- [docs/DATABASE.md](./docs/DATABASE.md) — 19-entity normalized schema & PostGIS mapping
- [docs/ML_METHODOLOGY.md](./docs/ML_METHODOLOGY.md) — Algorithms, evaluation, explainability, and limitations
- [docs/DATASETS.md](./docs/DATASETS.md) — Tamil Nadu demonstration dataset & Sentinel-2 specs
- [docs/DEMO_GUIDE.md](./docs/DEMO_GUIDE.md) — Step-by-step hackathon judge walkthrough
