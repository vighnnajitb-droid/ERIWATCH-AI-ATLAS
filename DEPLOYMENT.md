# ERIWATCH AI — ATLAS Public Deployment Runbook

**Architecture:**
- **Frontend:** Vercel (`frontend/`, React + Vite + TypeScript)
- **Backend:** Render (`backend/`, FastAPI via `render.yaml`)
- **Database:** Managed **PostgreSQL + PostGIS** (e.g., Supabase, Neon, Render Postgres with PostGIS enabled, or RDS) — **ephemeral SQLite is blocked when `APP_ENV=production`.**

> **Status:** Prepared for deployment — **NOT deployed yet.** No live public URL exists yet.

---

## 1. Files Prepared
- `.gitignore` — Excludes `*.db`, `backend/backups/`, `backend/downloads/`, `.env*`, `.venv/`, `node_modules/`, `dist/`.
- `frontend/vercel.json` — SPA rewrites + security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).
- `frontend/.env.example` & `frontend/src/vite-env.d.ts` — Documents `VITE_API_BASE_URL`.
- `frontend/src/api.ts` — Uses `import.meta.env.VITE_API_BASE_URL` in production (falls back to `/api` for Vite local dev proxy).
- `frontend/src/components/watershed/SouthIndiaInventory.tsx` — Routes CSV/JSON export links through `apiUrl()`.
- `render.yaml` — Render Web Service blueprint (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/api/health`).
- `backend/requirements.txt` — Includes `psycopg2-binary`, `pyproj`, `ijson`.
- `backend/app/core/config.py` — Normalizes `postgres://` → `postgresql+psycopg2://` and blocks `APP_ENV=production` startup on SQLite or default `SECRET_KEY`.
- `backend/scripts/migrate_sqlite_to_postgis.py` — Safe read-only-source, batched SQLite → PostgreSQL/PostGIS migrator with full row-count reconciliation.

---

## 2. Vercel Settings (Frontend)
- **Root Directory:** `frontend`
- **Framework Preset:** `Vite`
- **Build Command:** `npm run build`
- **Output Directory:** `dist`
- **Environment Variable:**
  - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com/api`

---

## 3. Render Settings (Backend)
- **Blueprint:** `render.yaml` (or manual Web Service with Root Directory `backend`)
- **Build Command:** `pip install --no-cache-dir -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/api/health`
- **Required Environment Variables:**
  - `APP_ENV=production`
  - `DEBUG=false`
  - `DATABASE_URL=postgresql+psycopg2://<USER>:<PASSWORD>@<HOST>:5432/<DB>`
  - `SECRET_KEY=<generate-strong-64-char-random-secret>`
  - `CORS_ORIGINS=https://<your-vercel-app>.vercel.app`
  - `DATA_MODE=demonstration`
- **Optional (Live Sentinel-2):**
  - `CDSE_CLIENT_ID=<copernicus-client-id>`
  - `CDSE_CLIENT_SECRET=<copernicus-client-secret>`
  *(When unset, `/api/satellite/cdse/status` honestly reports `credentials_required`.)*

---

## 4. Safe Migration Plan for the 74,259-Record Inventory
1. Provision a managed **PostgreSQL 16 + PostGIS 3.4** database (`~500 MB–1 GB+` storage recommended; current SQLite DB is `304 MB`).
2. Run a read-only dry-run from `ERIWATCH-AI-ATLAS\backend`:
   ```powershell
   .\.venv\Scripts\python.exe scripts\migrate_sqlite_to_postgis.py --dry-run
   ```
3. Run the batched migration (does **not** modify `eriwatch.db` or re-import NWIC ZIPs):
   ```powershell
   $env:TARGET_DATABASE_URL="postgresql+psycopg2://<USER>:<PASS>@<HOST>:5432/<DB>"
   .\.venv\Scripts\python.exe scripts\migrate_sqlite_to_postgis.py --batch-size 1000
   ```
4. Confirm `100%` row-count reconciliation (`74,259` `water_bodies`, `74,259` `water_body_boundaries`).

---

## 5. Security Checklist & Remaining Blockers
- **Must do before public launch:**
  - Provision PostgreSQL + PostGIS database (managed service with sufficient storage & SSL).
  - Rotate or disable seeded demo accounts (`authority@eriwatch.local`, `analyst@eriwatch.local`, `citizen@eriwatch.local`).
  - Push code to a private/public GitHub repo (verifying `.gitignore` excludes `*.db`, `backups/`, `downloads/`, `.env`).
  - Configure Render + Vercel environment variables (`DATABASE_URL`, `SECRET_KEY`, `CORS_ORIGINS`, `VITE_API_BASE_URL`).
  - Optionally add `CDSE_CLIENT_ID` / `CDSE_CLIENT_SECRET` for live Copernicus Sentinel-2 catalogue search.
  - Note: SQLite RTree (`wb_rtree`) is local-only; PostGIS deployment uses the spatial indexes defined in `backend/sql/postgis_schema.sql`.
