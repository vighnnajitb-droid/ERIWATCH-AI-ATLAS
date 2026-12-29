# ERIWATCH AI — REST API Reference

Base URL: `http://127.0.0.1:8000/api`  
Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | Service status, version, and data mode |
| `POST` | `/auth/login` | Public | Authenticate user and receive Bearer token |
| `GET` | `/auth/me` | Optional | Current authenticated user profile |
| `GET` | `/dashboard/summary` | Public | Command Center KPIs, aggregate series, activity, reports |
| `GET` | `/water-bodies` | Public | List monitored water bodies with filters & GeoJSON |
| `GET` | `/water-bodies/{id}/digital-twin` | Public | Complete historical digital twin profile |
| `GET` | `/satellite/band-spec` | Public | Sentinel-2 bands, NDWI/MNDWI formulas, caveats |
| `GET` | `/satellite/scenes` | Public | List satellite scene metadata |
| `POST` | `/satellite/scenes/{scene_id}/process` | Public | Run cloud-masked NDWI/MNDWI on a test scene |
| `GET` | `/satellite/compare?water_body_id=...` | Public | Compare baseline & latest scenes with change grid |
| `GET` | `/change-detection/{id}` | Public | Multi-temporal seasonal change analysis |
| `GET` | `/predictions/{id}?horizon_months=3` | Public | Anomaly detection, experimental forecast & attribution |
| `GET` | `/encroachment` | Public | Boundary contraction screening with legal disclaimer |
| `GET` | `/water-quality` | Public | Experimental spectral water-quality proxies |
| `GET` | `/health-index` | Public | Water-Body Health Index & default weights |
| `POST` | `/health-index/recalculate` | Public | Recalculate scores with custom weight vector |
| `GET` | `/community-reports` | Public | List submitted citizen observations |
| `POST` | `/community-reports` | Public | Submit observation (multipart form + photo validation) |
| `PATCH` | `/community-reports/{id}/moderate` | Authority/Analyst | Verify, dismiss, or mark duplicate |
| `POST` | `/investigations/{id}/run` | Optional | Execute AI Water Intelligence Agent & persist report |
| `GET` | `/investigations` | Public | List stored investigation reports |
| `GET` | `/investigations/{id}` | Public | Get single report with evidence & tool trace |
| `GET` | `/investigations/{id}/export` | Public | Export report as Markdown |
| `GET` | `/alerts` | Public | Rule-based inspection priority alerts |
| `PATCH` | `/alerts/{id}` | Authority/Analyst | Update alert workflow status |
| `GET` | `/inspections` | Public | List inspection assignments and field records |
| `POST` | `/inspections` | Authority/Analyst | Assign field inspection |
| `PATCH` | `/inspections/{id}` | Authority/Analyst | Update inspection status and add field record |
| `GET` | `/watershed/overview` | Public | Simplified basin catchment overview |
| `GET` | `/authority/overview` | Authority/Analyst | Model version registry & audit logs |
| `PATCH` | `/authority/water-bodies/{id}/status` | Authority | Update monitoring status |
