# ERIWATCH AI — Database Schema

The platform defines **19 normalized relational entities** in `backend/app/db/models.py` and provides a native **PostgreSQL + PostGIS** DDL script in `backend/sql/postgis_schema.sql` using `GEOMETRY(Point, 4326)` and `GEOMETRY(Polygon, 4326)` with GIST spatial indexes.

## Entities

1. `users` — RBAC accounts (`authority`, `analyst`, `community`)
2. `water_bodies` — Core registry (ID, coordinates, category, basin, catchment GeoJSON, provenance)
3. `water_body_boundaries` — Versioned GeoJSON polygons with geodesic area & perimeter
4. `satellite_scenes` — Sentinel-2 metadata, cloud/shadow percentages, quality flags, scene path
5. `water_spread_observations` — Derived area (km²), fill %, NDWI/MNDWI means & thresholds, spectral proxies
6. `rainfall_observations` — Monthly rainfall (mm) vs seasonal normal (mm)
7. `change_detection_results` — Baseline/comparison delta, change type, reliability notes
8. `anomaly_results` — Isolation Forest + Z-score results, severity, feature contributions
9. `forecast_results` — Experimental forecasts with uncertainty bounds & holdout metrics
10. `digital_twin_snapshots` — Compact point-in-time state summary
11. `water_health_assessments` — Composite score, rating, component scores, weights used
12. `community_reports` — Citizen observations, photo filename, duplicate flag, moderation status
13. `evidence_records` — Traceable evidence items linked to investigation reports
14. `investigation_reports` — Structured AI agent outputs, uncertainty statements, tool trace
15. `alerts` — Rule-based inspection alerts (`rule_id`, priority, status)
16. `inspection_assignments` — Assigned field verification tasks
17. `inspection_records` — Field inspector notes and verification outcome
18. `model_versions` — Registry of active and experimental ML/analytical models
19. `audit_logs` — Immutable trail of actions across community, analyst, and authority roles
