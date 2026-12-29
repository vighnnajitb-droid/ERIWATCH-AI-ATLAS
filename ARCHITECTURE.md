# ERIWATCH AI — System Architecture

```text
React + TypeScript + Vite (Leaflet + Recharts + Tailwind)
        │  (/api proxy)
        ▼
FastAPI REST API  (Pydantic validation · RBAC JWT auth · Audit logging)
        │
        ├── Intelligence Engine (backend/app/intelligence/)
        │     ├── geospatial_engine.py       (Shapely polygon validation, area/perimeter, haversine)
        │     ├── water_detection.py         (NDWI, MNDWI, Otsu threshold, pixel→area km²)
        │     ├── satellite_processor.py     (Sentinel-2 bands, SCL cloud mask, raster compare)
        │     ├── change_detection.py        (Seasonal delta, slope, reliability notes)
        │     ├── rainfall_analyzer.py       (3M cumulative anomaly, spread correlation)
        │     ├── anomaly_detector.py        (Isolation Forest + seasonal Z-score hybrid)
        │     ├── water_forecaster.py        (RF/XGBoost + seasonal baseline fallback, MAE/RMSE)
        │     ├── encroachment_analyzer.py   (Boundary contraction screening + legal disclaimer)
        │     ├── water_quality_analyzer.py  (NDTI/NDVI/NDCI-like spectral proxies)
        │     ├── health_index.py            (Configurable 6-component composite score 0-100)
        │     ├── explainability_engine.py   (SHAP detection + normalized feature attribution)
        │     └── intelligence_agent.py      (Auditable tool-calling investigation synthesizer)
        │
        ▼
SQLAlchemy 2.0 ORM  (19 normalized entities)
        ├── Default local MVP: SQLite (`backend/eriwatch.db`)
        └── Production GIS:    PostgreSQL + PostGIS (`backend/sql/postgis_schema.sql`)
```

## Design Principles

1. **Evidence Over Speculation:** Every investigation report attaches persisted `EvidenceRecord` rows linked to source observations, rainfall windows, anomaly outputs, forecasts, and verified/pending citizen reports.
2. **Honest Provenance:** Demonstration data, synthetic test rasters, experimental forecasts, and non-laboratory water-quality proxies are explicitly tagged in API responses and UI banners.
3. **Graceful Local Portability:** Heavy native libraries (`rasterio`, `geopandas`, `xgboost`, `shap`, `postgis`) are supported via clean fallback paths so the full MVP runs cleanly on Windows with zero external service dependencies.
4. **Role-Based Security:** Passwords use salted PBKDF2-SHA256 (`hmac.compare_digest`), tokens are HMAC-SHA256 signed JWT-format tokens, uploads enforce extension + 5 MB limits, and administrative endpoints enforce role checks and write `AuditLog` entries.
