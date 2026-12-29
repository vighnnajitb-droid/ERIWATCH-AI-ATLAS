"""Comprehensive automated test suite for ERIWATCH AI."""

import sys
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.intelligence.anomaly_detector import detect_anomalies
from app.intelligence.change_detection import analyze_temporal_changes
from app.intelligence.geospatial_engine import (
    make_ellipse_polygon,
    polygon_area_and_perimeter_km,
    validate_geojson_polygon,
)
from app.intelligence.health_index import compute_health_index
from app.intelligence.satellite_processor import (
    compare_two_scenes,
    generate_synthetic_sentinel2_scene,
    process_satellite_scene,
)
from app.intelligence.water_detection import classify_water_pixels, compute_mndwi, compute_ndwi
from app.intelligence.water_forecaster import generate_water_forecast
from app.main import app


def test_ndwi_and_mndwi_math():
    green = np.array([[0.12, 0.14], [0.20, 0.10]], dtype=np.float32)
    nir = np.array([[0.03, 0.30], [0.04, 0.25]], dtype=np.float32)
    swir = np.array([[0.02, 0.28], [0.02, 0.24]], dtype=np.float32)

    ndwi = compute_ndwi(green, nir)
    mndwi = compute_mndwi(green, swir)

    assert ndwi[0, 0] > 0.5
    assert ndwi[0, 1] < -0.2
    assert mndwi[0, 0] > 0.6
    assert mndwi[1, 1] < -0.3

    mask, stats = classify_water_pixels(mndwi, threshold=0.0, pixel_size_m=10.0)
    assert int(mask.sum()) == 2
    assert stats["water_pixels"] == 2
    assert stats["water_area_km2"] == pytest.approx(0.0002, rel=1e-3)


def test_geospatial_polygon_helpers():
    poly = make_ellipse_polygon(13.0124, 80.0596, 2.0, 2.0)
    ok, msg = validate_geojson_polygon(poly)
    assert ok, msg
    area_km2, perim_km = polygon_area_and_perimeter_km(poly)
    assert 8.0 < area_km2 < 18.0
    assert perim_km > 8.0


def test_satellite_scene_processing_and_comparison(tmp_path: Path):
    base_file = tmp_path / "base.npz"
    comp_file = tmp_path / "comp.npz"
    generate_synthetic_sentinel2_scene(base_file, fill_ratio=0.75, cloud_fraction=0.05, size=64, seed=1)
    generate_synthetic_sentinel2_scene(comp_file, fill_ratio=0.45, cloud_fraction=0.05, size=64, seed=2)

    base_res = process_satellite_scene(base_file)
    comp_res = process_satellite_scene(comp_file)
    assert base_res["mndwi"]["water_area_km2"] > comp_res["mndwi"]["water_area_km2"]

    diff = compare_two_scenes(base_res, comp_res)
    assert diff["delta_pct"] < -10.0
    assert diff["change_classification"] == "reduction"


def test_change_detection_and_anomaly_and_forecast():
    obs = []
    rain = []
    for i in range(18):
        yr = 2025 + i // 12
        mo = i % 12 + 1
        area = 10.0 - (0.0 if i < 15 else 3.8)
        obs.append({"observation_date": f"{yr}-{mo:02d}-15T00:00:00+00:00", "water_area_km2": area, "cloud_cover_pct": 5.0})
        rain.append({"observation_date": f"{yr}-{mo:02d}-15T00:00:00+00:00", "rainfall_mm": 80.0, "seasonal_normal_mm": 80.0})

    cd = analyze_temporal_changes(obs)
    assert cd["status"] == "ok"
    assert cd["delta_pct"] < -25.0

    anoms = detect_anomalies(obs, rain)
    assert len(anoms) == 18
    assert anoms[-1]["is_anomaly"] is True

    fc = generate_water_forecast(obs, rain, horizon_months=3, reference_area_km2=12.0)
    assert len(fc["forecasts"]) == 3
    assert fc["is_experimental"] is True
    assert fc["metrics"]["mae_km2"] is not None

    health = compute_health_index(obs, {"status": "ok", "rainfall_anomaly_pct": 0.0}, 12.0)
    assert 0.0 <= health["composite_score"] <= 100.0


def test_end_to_end_api_workflow():
    with TestClient(app) as client:
        # 1. Health & Command Center
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        dash = client.get("/api/dashboard/summary")
        assert dash.status_code == 200
        assert dash.json()["kpis"]["total_water_bodies"] == 8

        # 2. Digital Twin
        twin = client.get("/api/water-bodies/WB-TN-006/digital-twin")
        assert twin.status_code == 200
        assert twin.json()["profile"]["name"] == "Madurantakam Lake"
        assert len(twin.json()["observations"]) == 24

        # 3. Satellite scene comparison (real band math on synthetic test rasters)
        comp = client.get("/api/satellite/compare?water_body_id=WB-TN-006")
        assert comp.status_code == 200
        assert "preview_grids" in comp.json()["comparison"]

        # 4. Predictions
        pred = client.get("/api/predictions/WB-TN-006?horizon_months=3")
        assert pred.status_code == 200
        assert len(pred.json()["forecast"]["forecasts"]) == 3

        # 5. AI Investigation Agent + Markdown export
        inv = client.post("/api/investigations/WB-TN-006/run")
        assert inv.status_code == 201
        inv_data = inv.json()
        assert len(inv_data["evidence"]) >= 4
        assert len(inv_data["tool_trace"]) >= 6

        exp = client.get(f"/api/investigations/{inv_data['id']}/export")
        assert exp.status_code == 200
        assert "AI Evidence Investigation" in exp.text

        # 6. Community submission
        sub = client.post(
            "/api/community-reports",
            data={
                "water_body_id": "WB-TN-001",
                "category": "maintenance",
                "title": "Test observation from pytest",
                "description": "Verifying community ingestion endpoint.",
                "latitude": "13.012",
                "longitude": "80.060",
                "reporter_alias": "Pytest Bot",
            },
        )
        assert sub.status_code == 201

        # 7. RBAC Authority Portal
        unauth = client.get("/api/authority/overview")
        assert unauth.status_code == 401

        login = client.post(
            "/api/auth/login",
            json={"email": "authority@eriwatch.local", "password": "Authority@2026"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]

        auth_ov = client.get("/api/authority/overview", headers={"Authorization": f"Bearer {token}"})
        assert auth_ov.status_code == 200
        assert len(auth_ov.json()["model_versions"]) >= 5
