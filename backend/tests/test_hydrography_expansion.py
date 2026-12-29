"""Automated tests for South India Hydrographic Expansion (Kerala, Tamil Nadu, Puducherry)."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import models
from app.db.session import SessionLocal
from app.main import app


def _login(client: TestClient, email: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_dataset_registry_and_state_coverage():
    with TestClient(app) as client:
        ds = client.get("/api/hydrography/datasets")
        assert ds.status_code == 200
        keys = {d["dataset_key"] for d in ds.json()}
        assert {"nwdp_wb_tn", "nwdp_wb_py", "nwdp_wb_kl", "india_wris_basins", "bhuvan_nrsc_wbis", "isro_river_basin_atlas", "eriwatch_demo_tn"} <= keys

        st = client.get("/api/hydrography/states")
        assert st.status_code == 200
        regions = {r["state"]: r for r in st.json()["regions"]}
        assert set(regions.keys()) == {"Kerala", "Tamil Nadu", "Puducherry"}
        assert regions["Tamil Nadu"]["water_body_count"] >= 8
        assert regions["Tamil Nadu"]["river_segment_count"] >= 6
        assert regions["Kerala"]["water_body_count"] >= 9196
        assert regions["Puducherry"]["water_body_count"] >= 562


def test_bbox_pagination_filters_and_search():
    with TestClient(app) as client:
        # Pagination
        p = client.get("/api/hydrography/water-bodies?state=Tamil%20Nadu&page=1&page_size=3")
        assert p.status_code == 200
        data = p.json()
        assert data["total"] >= 8
        assert len(data["items"]) == 3
        assert data["total_pages"] >= 3

        # District filter
        d = client.get("/api/hydrography/water-bodies?district=Chennai")
        assert d.status_code == 200
        assert all("Chennai" in item["district"] for item in d.json()["items"])

        # Bounding box (around Chennai lakes)
        b = client.get("/api/hydrography/water-bodies?bbox=80.0,12.9,80.3,13.3")
        assert b.status_code == 200
        assert b.json()["total"] >= 4

        # Invalid bbox -> 400
        assert client.get("/api/hydrography/water-bodies?bbox=bad").status_code == 400
        assert client.get("/api/hydrography/water-bodies?bbox=81,13,80,12").status_code == 400

        # River list with bbox
        rv = client.get("/api/hydrography/rivers?state=Tamil%20Nadu&bbox=79.8,12.9,80.3,13.3")
        assert rv.status_code == 200
        assert rv.json()["total"] >= 2

        # Global search across water bodies & rivers
        sr = client.get("/api/hydrography/search?q=Poondi")
        assert sr.status_code == 200
        assert len(sr.json()["water_bodies"]) >= 1
        assert len(sr.json()["rivers"]) >= 1


def test_ingestion_geometry_repair_duplicate_detection_and_rbac():
    fc = {
        "type": "FeatureCollection",
        "features": [
            # 1. Valid Kerala lake
            {
                "type": "Feature",
                "properties": {"source_feature_id": "TEST-KL-001", "name": "Test Periyar Pond", "district": "Ernakulam", "category": "pond"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[76.25, 10.00], [76.26, 10.00], [76.26, 10.01], [76.25, 10.01], [76.25, 10.00]]],
                },
            },
            # 2. Duplicate exact source_feature_id -> must skip
            {
                "type": "Feature",
                "properties": {"source_feature_id": "TEST-KL-001", "name": "Test Periyar Pond", "district": "Ernakulam", "category": "pond"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[76.25, 10.00], [76.26, 10.00], [76.26, 10.01], [76.25, 10.01], [76.25, 10.00]]],
                },
            },
            # 3. Same name BUT far away (>0.5 km) -> MUST NOT merge!
            {
                "type": "Feature",
                "properties": {"source_feature_id": "TEST-KL-002", "name": "Test Periyar Pond", "district": "Idukki", "category": "pond"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[76.95, 9.80], [76.96, 9.80], [76.96, 9.81], [76.95, 9.81], [76.95, 9.80]]],
                },
            },
            # 4. Self-intersecting bowtie polygon -> repaired via buffer(0)
            {
                "type": "Feature",
                "properties": {"source_feature_id": "TEST-KL-003", "name": "Repaired Bowtie Tank", "district": "Thrissur", "category": "tank"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[76.20, 10.50], [76.22, 10.52], [76.22, 10.50], [76.20, 10.52], [76.20, 10.50]]],
                },
            },
            # 5. Missing geometry -> skipped_invalid
            {
                "type": "Feature",
                "properties": {"source_feature_id": "TEST-KL-004", "name": "No Geom"},
                "geometry": None,
            },
        ],
    }

    with TestClient(app) as client:
        # Unauth -> 401
        assert client.post("/api/hydrography/import", json={"dataset_key": "test_temp_kl", "default_state": "Kerala", "feature_collection": fc}).status_code == 401

        # Citizen -> 403
        cit_tok = _login(client, "citizen@eriwatch.local", "Citizen@2026")
        assert client.post(
            "/api/hydrography/import",
            json={"dataset_key": "test_temp_kl", "default_state": "Kerala", "feature_collection": fc},
            headers={"Authorization": f"Bearer {cit_tok}"},
        ).status_code == 403

        # Analyst -> 201
        ana_tok = _login(client, "analyst@eriwatch.local", "Analyst@2026")
        res = client.post(
            "/api/hydrography/import",
            json={"dataset_key": "test_temp_kl", "default_state": "Kerala", "feature_collection": fc},
            headers={"Authorization": f"Bearer {ana_tok}"},
        )
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["imported"] == 3  # KL-001, KL-002 (same name far away NOT merged!), KL-003 (repaired)
        assert body["duplicates_flagged"] == 1
        assert body["repaired_geometries"] == 1
        assert body["skipped_invalid"] == 1

    # Clean up temp test rows so eriwatch.db stays pristine
    db = SessionLocal()
    try:
        db.query(models.WaterBody).filter(models.WaterBody.source_dataset == "test_temp_kl").delete()
        db.query(models.AuditLog).filter(models.AuditLog.entity_id == "test_temp_kl").delete()
        db.commit()
    finally:
        db.close()
