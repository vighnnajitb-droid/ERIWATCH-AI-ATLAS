"""Master completion verification tests: RTree spatial index, polygon intersection,
3-state South India official inventory, CSV/JSON provenance exports, and admin health.
"""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.intelligence.spatial_index import polygon_intersects_viewport
from app.main import app


def _login(client: TestClient, email: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_polygon_viewport_intersection_cases():
    # Polygon fully inside viewport
    inside_poly = {"type": "Polygon", "coordinates": [[[80.1, 13.0], [80.2, 13.0], [80.2, 13.1], [80.1, 13.1], [80.1, 13.0]]]}
    assert polygon_intersects_viewport(inside_poly, 80.0, 12.9, 80.3, 13.2) is True

    # Polygon crossing viewport edge (centroid outside!)
    edge_poly = {"type": "Polygon", "coordinates": [[[79.5, 13.0], [80.05, 13.0], [80.05, 13.1], [79.5, 13.1], [79.5, 13.0]]]}
    assert polygon_intersects_viewport(edge_poly, 80.0, 12.9, 80.3, 13.2) is True

    # Polygon completely outside viewport
    out_poly = {"type": "Polygon", "coordinates": [[[76.0, 9.0], [76.1, 9.0], [76.1, 9.1], [76.0, 9.1], [76.0, 9.0]]]}
    assert polygon_intersects_viewport(out_poly, 80.0, 12.9, 80.3, 13.2) is False


def test_three_state_official_inventory_exports_and_admin_health():
    with TestClient(app) as client:
        # 1. Verify exact 3-state official counts
        st = client.get("/api/hydrography/states")
        assert st.status_code == 200
        regions = {r["state"]: r for r in st.json()["regions"]}
        assert regions["Tamil Nadu"]["official_source_count"] == 64493
        assert regions["Tamil Nadu"]["demonstration_count"] == 8
        assert regions["Kerala"]["official_source_count"] == 9196
        assert regions["Puducherry"]["official_source_count"] == 562
        assert regions["Tamil Nadu"]["geometry_completeness_pct"] == 100.0
        assert regions["Kerala"]["geometry_completeness_pct"] == 100.0
        assert regions["Puducherry"]["geometry_completeness_pct"] == 100.0

        # 2. Out-of-range bbox rejected with 400
        assert client.get("/api/hydrography/water-bodies?bbox=190,10,200,15").status_code == 400

        # 3. RTree-backed bbox query returns spatial_index metadata
        bb = client.get("/api/hydrography/water-bodies?bbox=76.25,9.70,76.40,9.85&page=1&page_size=10")
        assert bb.status_code == 200
        assert bb.json()["spatial_index"] == "rtree_polygon_intersection"
        assert bb.json()["total"] >= 1

        # 4. CSV export
        csv_res = client.get("/api/hydrography/export/inventory.csv?state=Puducherry&limit=50")
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.headers["content-type"]
        lines = csv_res.text.strip().splitlines()
        assert len(lines) == 51  # header + 50 rows

        # 5. Provenance JSON export
        prov = client.get("/api/hydrography/export/provenance.json")
        assert prov.status_code == 200
        assert len(prov.json()["datasets"]) >= 7

        # 6. Admin system health RBAC & exact RTree count
        assert client.get("/api/hydrography/admin/system-health").status_code == 401
        cit_tok = _login(client, "citizen@eriwatch.local", "Citizen@2026")
        assert client.get("/api/hydrography/admin/system-health", headers={"Authorization": f"Bearer {cit_tok}"}).status_code == 403

        auth_tok = _login(client, "authority@eriwatch.local", "Authority@2026")
        hlth = client.get("/api/hydrography/admin/system-health", headers={"Authorization": f"Bearer {auth_tok}"})
        assert hlth.status_code == 200
        hd = hlth.json()
        assert hd["water_bodies_total"] == 74259
        assert hd["boundaries_total"] == 74259
        assert hd["rtree_indexed_polygons"] == 74259
