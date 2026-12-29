"""Tests for River Connectivity Explorer, Historical Lake Comparison, and AI Watershed Risk Investigator."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app


def _login(client: TestClient, email: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_connectivity_relationships_and_invalid_id():
    with TestClient(app) as client:
        # Poondi connects via CHN-KOS-02 to Cholavaram and Puzhal
        r = client.get("/api/watershed/connectivity/WB-TN-003")
        assert r.status_code == 200
        d = r.json()
        assert d["data_source_type"] == "demonstration_schematic"
        assert "CHN-KOS-02" in d["connected_river_ids"]
        assert "WB-TN-004" in d["connected_water_body_ids"]
        assert "WB-TN-002" in d["connected_water_body_ids"]
        assert len(d["connectivity_paths"]) >= 2
        assert all(seg["flow_status"] == "Data unavailable" for seg in d["connected_segments"])

        # Invalid lake ID -> 404
        bad = client.get("/api/watershed/connectivity/WB-INVALID")
        assert bad.status_code == 404


def test_historical_lake_comparison_validation_and_alignment():
    with TestClient(app) as client:
        # Valid 3-lake comparison
        r = client.get("/api/watershed/compare-lakes?ids=WB-TN-001,WB-TN-006,WB-TN-007")
        assert r.status_code == 200
        d = r.json()
        assert len(d["lakes"]) == 3
        assert d["common_month_count"] == 24
        row = d["series"][0]
        assert "WB-TN-001_area" in row and "WB-TN-001_norm" in row
        assert all(l["data_source_type"] == "demonstration" for l in d["lakes"])

        # <2 lakes -> 400
        too_few = client.get("/api/watershed/compare-lakes?ids=WB-TN-001")
        assert too_few.status_code == 400

        # >4 lakes -> 400
        too_many = client.get("/api/watershed/compare-lakes?ids=WB-TN-001,WB-TN-002,WB-TN-003,WB-TN-004,WB-TN-005")
        assert too_many.status_code == 400

        # Unknown ID -> 404
        bad = client.get("/api/watershed/compare-lakes?ids=WB-TN-001,WB-NOPE")
        assert bad.status_code == 404


def test_ai_watershed_risk_investigator_rbac_and_targets():
    with TestClient(app) as client:
        # Unauthenticated -> 401
        r_unauth = client.post(
            "/api/watershed/investigate",
            json={"target_type": "watershed", "target_id": "WS-TN-PLR"},
        )
        assert r_unauth.status_code == 401

        # Citizen -> 403
        cit_tok = _login(client, "citizen@eriwatch.local", "Citizen@2026")
        r_cit = client.post(
            "/api/watershed/investigate",
            json={"target_type": "watershed", "target_id": "WS-TN-PLR"},
            headers={"Authorization": f"Bearer {cit_tok}"},
        )
        assert r_cit.status_code == 403

        # Analyst -> 201 for watershed, river, and lake targets
        ana_tok = _login(client, "analyst@eriwatch.local", "Analyst@2026")
        hdr = {"Authorization": f"Bearer {ana_tok}"}

        r_ws = client.post("/api/watershed/investigate", json={"target_type": "watershed", "target_id": "WS-TN-PLR"}, headers=hdr)
        assert r_ws.status_code == 201
        ws_rep = r_ws.json()
        assert len(ws_rep["evidence"]) >= 1
        assert len(ws_rep["structured_payload"]["findings"]) >= 1
        f0 = ws_rep["structured_payload"]["findings"][0]
        assert {"finding", "supporting_observation", "observation_date", "data_source", "confidence_uncertainty", "recommended_verification_action"} <= set(f0.keys())

        # Markdown export works for the generated report
        r_exp = client.get(f"/api/investigations/{ws_rep['id']}/export")
        assert r_exp.status_code == 200
        assert "Watershed Risk Investigation" in r_exp.text

        r_riv = client.post("/api/watershed/investigate", json={"target_type": "river", "target_id": "CHN-KOS-02"}, headers=hdr)
        assert r_riv.status_code == 201
        assert any("unavailable" in f["finding"].lower() or "missing" in f["finding"].lower() for f in r_riv.json()["structured_payload"]["findings"])

        r_lake = client.post("/api/watershed/investigate", json={"target_type": "lake", "target_id": "WB-TN-006"}, headers=hdr)
        assert r_lake.status_code == 201

        # Invalid target IDs -> 404
        assert client.post("/api/watershed/investigate", json={"target_type": "watershed", "target_id": "WS-BAD"}, headers=hdr).status_code == 404
        assert client.post("/api/watershed/investigate", json={"target_type": "river", "target_id": "RIV-BAD"}, headers=hdr).status_code == 404
        assert client.post("/api/watershed/investigate", json={"target_type": "lake", "target_id": "WB-BAD"}, headers=hdr).status_code == 404
