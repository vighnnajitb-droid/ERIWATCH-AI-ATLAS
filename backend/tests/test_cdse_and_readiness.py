"""Production readiness tests for CDSE Sentinel-2 client status & multi-region bbox queries."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app


def test_cdse_status_and_honest_unconfigured_search():
    with TestClient(app) as client:
        st = client.get("/api/satellite/cdse/status")
        assert st.status_code == 200
        d = st.json()
        assert d["provider"] == "Copernicus Data Space Ecosystem (CDSE)"
        assert d["configured"] is False
        assert d["status"] == "credentials_required"

        sr = client.get("/api/satellite/cdse/search?water_body_id=WB-TN-001")
        assert sr.status_code == 200
        sd = sr.json()
        assert sd["configured"] is False
        assert sd["products"] == []
        assert "No synthetic scenes fabricated" in sd["message"]

        assert client.get("/api/satellite/cdse/search?water_body_id=WB-NONE").status_code == 404


def test_multi_region_bbox_queries():
    with TestClient(app) as client:
        for state, bbox in [
            ("Tamil Nadu", "80.00,12.85,80.35,13.25"),
            ("Kerala", "76.20,9.65,76.50,10.05"),
            ("Puducherry", "79.70,11.85,79.90,12.02"),
        ]:
            r = client.get(f"/api/hydrography/water-bodies?state={state}&bbox={bbox}&page=1&page_size=25")
            assert r.status_code == 200
            body = r.json()
            assert body["total"] > 0
            assert body["spatial_index"] == "rtree_polygon_intersection"
