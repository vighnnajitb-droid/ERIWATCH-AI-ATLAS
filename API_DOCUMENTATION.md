# ERIWATCH AI — API Documentation

Interactive OpenAPI/Swagger documentation: `http://127.0.0.1:8000/docs`

- **Core & Dashboard:** `GET /api/health`, `GET /api/dashboard/summary`
- **Auth:** `POST /api/auth/login`, `GET /api/auth/me`
- **Water Bodies & Digital Twins:** `GET /api/water-bodies`, `GET /api/water-bodies/{id}/digital-twin`
- **Satellite & CDSE:** `GET /api/satellite/band-spec`, `GET /api/satellite/scenes`, `POST /api/satellite/scenes/{id}/process`, `GET /api/satellite/compare`, `GET /api/satellite/cdse/status`, `GET /api/satellite/cdse/search`
- **Analytics:** `GET /api/change-detection/{id}`, `GET /api/predictions/{id}`, `GET /api/encroachment`, `GET /api/water-quality`, `GET /api/health-index`, `POST /api/health-index/recalculate`
- **Watershed & Hydrography:** `GET /api/watershed/overview`, `GET /api/watershed/intelligence`, `GET /api/watershed/connectivity/{id}`, `GET /api/watershed/compare-lakes`, `POST /api/watershed/investigate` *(RBAC)*
- **South India Inventory:** `GET /api/hydrography/datasets`, `GET /api/hydrography/states`, `GET /api/hydrography/water-bodies`, `GET /api/hydrography/rivers`, `GET /api/hydrography/search`, `POST /api/hydrography/import` *(RBAC)*, `GET /api/hydrography/export/inventory.csv`, `GET /api/hydrography/export/provenance.json`, `GET /api/hydrography/admin/system-health` *(RBAC)*
- **Community, Alerts, Investigations, Authority:** `GET/POST /api/community-reports`, `PATCH /api/community-reports/{id}/moderate` *(RBAC)*, `POST /api/investigations/{id}/run`, `GET /api/investigations`, `GET /api/investigations/{id}/export`, `GET /api/alerts`, `PATCH /api/alerts/{id}` *(RBAC)*, `GET/POST/PATCH /api/inspections` *(RBAC)*, `GET /api/authority/overview` *(RBAC)*
