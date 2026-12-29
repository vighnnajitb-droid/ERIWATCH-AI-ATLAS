"""Idempotent seed script generating a transparent, geographically grounded demonstration dataset
for 8 real water bodies in Tamil Nadu (Chennai / Kanchipuram / Chengalpattu / Cuddalore basins).

All records are explicitly tagged `data_source_type = "demonstration"` so the UI never
misrepresents sample observations as live satellite feeds.
"""

import calendar
import math
from datetime import datetime, timezone
from typing import Dict, List

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db import models
from app.intelligence.anomaly_detector import detect_anomalies
from app.intelligence.change_detection import analyze_temporal_changes
from app.intelligence.geospatial_engine import make_ellipse_polygon, polygon_area_and_perimeter_km
from app.intelligence.health_index import compute_health_index
from app.intelligence.rainfall_analyzer import analyze_rainfall_context
from app.intelligence.satellite_processor import generate_synthetic_sentinel2_scene
from app.intelligence.water_forecaster import generate_water_forecast

# Real approximate coordinates of major Tamil Nadu water bodies
WATER_BODIES_SPEC = [
    {
        "id": "WB-TN-001",
        "name": "Chembarambakkam Lake",
        "district": "Kanchipuram",
        "basin": "Adyar Basin",
        "category": "reservoir",
        "lat": 13.0124,
        "lon": 80.0596,
        "ref_area": 25.5,
        "elevation_m": 26.0,
        "r_lat": 2.6,
        "r_lon": 3.1,
        "primary_use": "Drinking water supply & flood regulation",
        "tile": "T44PMV",
        "phase": 0.4,
        "profile": "healthy",
    },
    {
        "id": "WB-TN-002",
        "name": "Puzhal (Red Hills) Lake",
        "district": "Tiruvallur",
        "basin": "Kosasthalaiyar Basin",
        "category": "reservoir",
        "lat": 13.1650,
        "lon": 80.1750,
        "ref_area": 18.2,
        "elevation_m": 15.0,
        "r_lat": 2.2,
        "r_lon": 2.6,
        "primary_use": "Municipal drinking water reservoir",
        "tile": "T44PMV",
        "phase": 1.1,
        "profile": "healthy",
    },
    {
        "id": "WB-TN-003",
        "name": "Poondi Reservoir",
        "district": "Tiruvallur",
        "basin": "Kosasthalaiyar Basin",
        "category": "reservoir",
        "lat": 13.1869,
        "lon": 79.8655,
        "ref_area": 32.6,
        "elevation_m": 42.0,
        "r_lat": 2.9,
        "r_lon": 3.6,
        "primary_use": "Major storage reservoir & Krishna canal receipt",
        "tile": "T44PMV",
        "phase": 2.0,
        "profile": "moderate_watch",
    },
    {
        "id": "WB-TN-004",
        "name": "Cholavaram Lake",
        "district": "Tiruvallur",
        "basin": "Kosasthalaiyar Basin",
        "category": "reservoir",
        "lat": 13.2186,
        "lon": 80.1460,
        "ref_area": 6.6,
        "elevation_m": 19.0,
        "r_lat": 1.3,
        "r_lon": 1.6,
        "primary_use": "Secondary drinking water balancing tank",
        "tile": "T44PMV",
        "phase": 2.7,
        "profile": "healthy",
    },
    {
        "id": "WB-TN-005",
        "name": "Veeranam Lake",
        "district": "Cuddalore",
        "basin": "Lower Cauvery Basin",
        "category": "tank",
        "lat": 11.3519,
        "lon": 79.5469,
        "ref_area": 26.0,
        "elevation_m": 13.5,
        "r_lat": 3.8,
        "r_lon": 2.1,
        "primary_use": "Irrigation & Chennai bulk water transfer",
        "tile": "T44PKT",
        "phase": 0.9,
        "profile": "moderate_watch",
    },
    {
        "id": "WB-TN-006",
        "name": "Madurantakam Lake",
        "district": "Chengalpattu",
        "basin": "Palar Basin",
        "category": "tank",
        "lat": 12.5015,
        "lon": 79.8780,
        "ref_area": 9.8,
        "elevation_m": 32.0,
        "r_lat": 1.6,
        "r_lon": 1.9,
        "primary_use": "Traditional irrigation tank (Eri)",
        "tile": "T44PMU",
        "phase": 1.8,
        "profile": "declining_anomaly",
    },
    {
        "id": "WB-TN-007",
        "name": "Velachery Lake",
        "district": "Chennai",
        "basin": "Adyar-Pallikaranai Basin",
        "category": "lake",
        "lat": 12.9840,
        "lon": 80.2209,
        "ref_area": 0.55,
        "elevation_m": 8.0,
        "r_lat": 0.42,
        "r_lon": 0.46,
        "primary_use": "Urban stormwater retention & groundwater recharge",
        "tile": "T44PMV",
        "phase": 3.2,
        "profile": "urban_stress",
    },
    {
        "id": "WB-TN-008",
        "name": "Pallikaranai Marsh Wetland",
        "district": "Chennai",
        "basin": "Adyar-Pallikaranai Basin",
        "category": "wetland",
        "lat": 12.9367,
        "lon": 80.2141,
        "ref_area": 6.9,
        "elevation_m": 4.0,
        "r_lat": 1.75,
        "r_lon": 1.25,
        "primary_use": "Urban wetland flood sponge & biodiversity habitat",
        "tile": "T44PMV",
        "phase": 1.5,
        "profile": "declining_anomaly",
    },
]

# Typical coastal Tamil Nadu monthly rainfall normals (mm) — Northeast Monsoon peaks Oct-Dec
TN_MONTHLY_NORMAL_RAIN = {
    1: 24.0, 2: 12.0, 3: 15.0, 4: 28.0, 5: 44.0, 6: 62.0,
    7: 98.0, 8: 122.0, 9: 135.0, 10: 265.0, 11: 315.0, 12: 165.0,
}

# Typical seasonal fill-fraction pattern following NE Monsoon
TN_SEASONAL_FILL = {
    1: 0.86, 2: 0.78, 3: 0.69, 4: 0.60, 5: 0.51, 6: 0.47,
    7: 0.50, 8: 0.56, 9: 0.63, 10: 0.78, 11: 0.91, 12: 0.92,
}


def seed_database(db: Session) -> None:
    if db.query(models.WaterBody).count() > 0:
        return

    # 1. Seed Users
    users = [
        models.User(
            email="authority@eriwatch.local",
            full_name="Dr. Kavitha Sundaram",
            role="authority",
            organization="Tamil Nadu Water Resources Intelligence Cell (Demo)",
            password_hash=hash_password("Authority@2026"),
        ),
        models.User(
            email="analyst@eriwatch.local",
            full_name="Arjun Krishnan",
            role="analyst",
            organization="ERIWATCH Geospatial Team (Demo)",
            password_hash=hash_password("Analyst@2026"),
        ),
        models.User(
            email="citizen@eriwatch.local",
            full_name="Meera Narayanan",
            role="community",
            organization="Community Watershed Volunteer",
            password_hash=hash_password("Citizen@2026"),
        ),
    ]
    db.add_all(users)

    # 2. Seed Model Versions Registry
    model_versions = [
        models.ModelVersion(
            model_key="water_detection",
            display_name="NDWI / MNDWI Otsu Classifier",
            version="v1.0",
            algorithm="Spectral Band Ratio + Otsu Thresholding (Sentinel-2 B03/B08/B11)",
            status="active",
            notes="Horizontal surface water-spread estimation only; does not infer depth or volume.",
        ),
        models.ModelVersion(
            model_key="anomaly_detector",
            display_name="Hybrid Environmental Anomaly Detector",
            version="isolation_forest_v1.0",
            algorithm="Scikit-learn Isolation Forest + Seasonal Z-Score",
            status="active",
            notes="Combines seasonal spread deviation, rapid MoM shifts, and rainfall anomaly context.",
        ),
        models.ModelVersion(
            model_key="water_forecaster",
            display_name="Experimental Water-Spread Forecaster",
            version="water_forecaster_v1.0",
            algorithm="Random Forest Regressor (XGBoost auto-upgrade when installed) + Seasonal Baseline fallback",
            status="experimental",
            notes="Evaluated via time-series holdout MAE/RMSE; assumes climatological-normal future rainfall.",
        ),
        models.ModelVersion(
            model_key="health_index",
            display_name="Composite Water-Body Health Index",
            version="health_index_v1.0",
            algorithm="Configurable Weighted Multi-Indicator Scoring (0-100)",
            status="active",
            notes="Decision-support indicator; not an officially recognized regulatory standard.",
        ),
        models.ModelVersion(
            model_key="intelligence_agent",
            display_name="Explainable AI Investigation Agent",
            version="eriwatch_agent_v1.0",
            algorithm="Auditable Tool-Calling Evidence Synthesizer",
            status="active",
            notes="Strictly grounds statements in stored DB metrics with explicit uncertainty statements.",
        ),
    ]
    db.add_all(model_versions)
    db.flush()

    rng = np.random.default_rng(202612)

    # 3. Seed 8 Tamil Nadu Water Bodies + 24 monthly observations each (Jan 2025 – Dec 2026)
    months_seq = [(2025, m) for m in range(1, 13)] + [(2026, m) for m in range(1, 13)]

    for idx, spec in enumerate(WATER_BODIES_SPEC):
        boundary_geo = make_ellipse_polygon(
            spec["lat"], spec["lon"], spec["r_lat"], spec["r_lon"], points=28, irregularity=0.14, phase=spec["phase"]
        )
        b_area, b_perim = polygon_area_and_perimeter_km(boundary_geo)

        catchment_geo = make_ellipse_polygon(
            spec["lat"] + 0.012, spec["lon"] - 0.014, spec["r_lat"] * 2.1, spec["r_lon"] * 2.2,
            points=24, irregularity=0.18, phase=spec["phase"] + 0.8
        )
        c_area, _ = polygon_area_and_perimeter_km(catchment_geo)

        wb = models.WaterBody(
            id=spec["id"],
            name=spec["name"],
            district=spec["district"],
            state="Tamil Nadu",
            basin=spec["basin"],
            category=spec["category"],
            latitude=spec["lat"],
            longitude=spec["lon"],
            reference_area_km2=spec["ref_area"],
            elevation_m=spec["elevation_m"],
            primary_use=spec["primary_use"],
            data_source_type="demonstration",
            source_notes="Demonstration dataset grounded on real Tamil Nadu water-body coordinates and approximate boundaries. Synthetic Sentinel-2-structured test rasters included for live NDWI/MNDWI processing.",
            catchment_geojson=catchment_geo,
            catchment_area_km2=round(c_area, 2),
        )
        db.add(wb)
        db.flush()

        db.add(
            models.WaterBodyBoundary(
                water_body_id=wb.id,
                version=1,
                geojson=boundary_geo,
                area_km2=b_area,
                perimeter_km=b_perim,
                source="demonstration_approx_polygon",
                is_active=True,
            )
        )

        obs_dicts: List[Dict] = []
        rain_dicts: List[Dict] = []
        latest_fill = 0.7

        for step, (yr, mo) in enumerate(months_seq):
            obs_dt = datetime(yr, mo, min(15, calendar.monthrange(yr, mo)[1]), 5, 10, tzinfo=timezone.utc)
            normal_rain = TN_MONTHLY_NORMAL_RAIN[mo]
            rain_factor = float(np.clip(1.0 + rng.normal(0.0, 0.18), 0.35, 1.55))

            fill = TN_SEASONAL_FILL[mo] + float(rng.normal(0.0, 0.032))
            cloud_pct = float(np.clip((18.0 if mo in (10, 11, 12) else 7.0) + rng.normal(0, 5.0), 1.5, 42.0))
            turbidity = float(np.clip(0.035 + rng.normal(0, 0.015), 0.005, 0.22))
            veg_proxy = float(np.clip(0.18 + rng.normal(0, 0.03), 0.08, 0.45))
            algal_proxy = float(np.clip(0.05 + rng.normal(0, 0.02), 0.01, 0.28))

            # Inject realistic multi-month stress signatures on selected water bodies
            if spec["profile"] == "declining_anomaly" and step >= 16:
                decline = (step - 15) * 0.042
                fill -= decline
                veg_proxy += (step - 15) * 0.018
                turbidity += 0.025
                if step >= 20:
                    rain_factor *= 0.68
            elif spec["profile"] == "urban_stress" and step >= 15:
                fill -= 0.16 + (step - 14) * 0.025
                turbidity += 0.085
                algal_proxy += 0.095
                veg_proxy += 0.09
            elif spec["profile"] == "moderate_watch" and step >= 19:
                fill -= 0.11

            fill = float(np.clip(fill, 0.24, 0.99))
            latest_fill = fill
            area_km2 = round(spec["ref_area"] * fill, 3)
            rainfall_mm = round(normal_rain * rain_factor, 1)

            scene_id = f"S2_{spec['tile']}_{yr}{mo:02d}15_{spec['id']}"
            scene_file = None
            # Generate 2 real synthetic test scenes per water body (baseline 2025-12 & latest 2026-12)
            if (yr, mo) in ((2025, 12), (2026, 12)):
                out_path = settings.SCENES_DIR / f"{wb.id}_{yr}{mo:02d}.npz"
                generate_synthetic_sentinel2_scene(
                    out_path,
                    fill_ratio=fill,
                    cloud_fraction=cloud_pct / 100.0,
                    size=96,
                    seed=1000 + idx * 31 + yr * 3 + mo,
                    turbidity_level=min(1.0, turbidity * 3.2),
                    veg_ring_strength=min(1.0, veg_proxy * 2.1),
                )
                scene_file = out_path.name

            scene = models.SatelliteScene(
                id=scene_id,
                water_body_id=wb.id,
                platform="Sentinel-2B" if step % 2 == 0 else "Sentinel-2A",
                product_level="L2A",
                tile_id=spec["tile"],
                acquisition_date=obs_dt,
                cloud_cover_pct=round(cloud_pct, 1),
                shadow_cover_pct=round(cloud_pct * 0.28, 1),
                quality_flag="good" if cloud_pct < 15 else ("moderate" if cloud_pct < 35 else "poor"),
                bands_used=["B02", "B03", "B04", "B08", "B11", "SCL"],
                resolution_m=10,
                data_source_type="demonstration",
                scene_file_path=scene_file,
                metadata_json={"synthetic_test_raster": scene_file is not None, "crs": "EPSG:4326"},
            )
            db.add(scene)

            ndwi_mean = round(float(np.clip(0.18 + (fill - 0.5) * 0.55 + rng.normal(0, 0.02), -0.1, 0.72)), 4)
            mndwi_mean = round(float(np.clip(ndwi_mean + 0.06, -0.1, 0.80)), 4)
            reliability = round(float(np.clip(1.0 - cloud_pct / 100.0, 0.3, 0.99)), 3)

            obs = models.WaterSpreadObservation(
                water_body_id=wb.id,
                scene_id=scene_id,
                observation_date=obs_dt,
                water_area_km2=area_km2,
                fill_ratio_pct=round(fill * 100.0, 2),
                ndwi_mean=ndwi_mean,
                mndwi_mean=mndwi_mean,
                ndwi_threshold=0.04,
                mndwi_threshold=0.08,
                cloud_cover_pct=round(cloud_pct, 1),
                turbidity_proxy=round(turbidity, 4),
                vegetation_proxy=round(veg_proxy, 4),
                algal_proxy=round(algal_proxy, 4),
                reliability_score=reliability,
                data_source_type="demonstration",
                method="MNDWI_Otsu",
            )
            db.add(obs)

            rain = models.RainfallObservation(
                water_body_id=wb.id,
                observation_date=obs_dt,
                rainfall_mm=rainfall_mm,
                seasonal_normal_mm=normal_rain,
                source="demonstration_tn_climatology",
                data_source_type="demonstration",
            )
            db.add(rain)

            obs_dicts.append({
                "observation_date": obs_dt.isoformat(),
                "water_area_km2": area_km2,
                "fill_ratio_pct": round(fill * 100.0, 2),
                "cloud_cover_pct": round(cloud_pct, 1),
                "vegetation_proxy": round(veg_proxy, 4),
                "turbidity_proxy": round(turbidity, 4),
                "algal_proxy": round(algal_proxy, 4),
            })
            rain_dicts.append({
                "observation_date": obs_dt.isoformat(),
                "rainfall_mm": rainfall_mm,
                "seasonal_normal_mm": normal_rain,
            })

        db.flush()

        # Run Change Detection, Anomaly Detection, Forecast & Health Index
        cd = analyze_temporal_changes(obs_dicts)
        if cd.get("status") == "ok":
            db.add(
                models.ChangeDetectionResult(
                    water_body_id=wb.id,
                    baseline_date=datetime.fromisoformat(cd["baseline_date"]),
                    comparison_date=datetime.fromisoformat(cd["comparison_date"]),
                    baseline_area_km2=cd["baseline_area_km2"],
                    comparison_area_km2=cd["comparison_area_km2"],
                    delta_area_km2=cd["delta_area_km2"],
                    delta_pct=cd["delta_pct"],
                    change_type=cd["change_type"],
                    seasonal_adjusted=cd["seasonal_adjusted"],
                    reliability_note=cd["reliability_note"],
                    details_json=cd,
                )
            )

        anomalies = detect_anomalies(obs_dicts, rain_dicts)
        latest_anom = None
        for a in anomalies:
            row = models.AnomalyResult(
                water_body_id=wb.id,
                observation_date=datetime.fromisoformat(a["observation_date"]),
                is_anomaly=a["is_anomaly"],
                anomaly_score=a["anomaly_score"],
                seasonal_z_score=a["seasonal_z_score"],
                severity=a["severity"],
                reason=a["reason"],
                feature_contributions=a["feature_contributions"],
                model_version=a["model_version"],
            )
            db.add(row)
            latest_anom = a

        fc = generate_water_forecast(obs_dicts, rain_dicts, horizon_months=3, reference_area_km2=wb.reference_area_km2)
        for item in fc["forecasts"]:
            db.add(
                models.ForecastResult(
                    water_body_id=wb.id,
                    target_date=datetime.fromisoformat(item["target_date"]),
                    horizon_months=item["horizon_months"],
                    predicted_area_km2=item["predicted_area_km2"],
                    lower_bound_km2=item["lower_bound_km2"],
                    upper_bound_km2=item["upper_bound_km2"],
                    model_name=fc["model_name"],
                    model_version=fc["model_version"],
                    is_experimental=fc["is_experimental"],
                    metrics_json=fc["metrics"],
                    confidence_note=fc["confidence_note"],
                )
            )

        rain_ctx = analyze_rainfall_context(rain_dicts, obs_dicts)
        health = compute_health_index(obs_dicts, rain_ctx, wb.reference_area_km2, verified_community_issues=0)
        db.add(
            models.WaterHealthAssessment(
                water_body_id=wb.id,
                composite_score=health["composite_score"],
                rating=health["rating"],
                component_scores=health["component_scores"],
                weights_used=health["weights_used"],
                methodology_note=health["methodology_note"],
            )
        )

        # Rule-based Alerts & Digital Twin Snapshot
        active_alert_count = 0
        if latest_anom and (latest_anom["severity"] in ("high", "moderate") or cd.get("change_type") == "unusual_reduction"):
            prio = "high" if latest_anom["severity"] == "high" or cd.get("change_type") == "unusual_reduction" else "medium"
            active_alert_count = 1
            alert = models.Alert(
                water_body_id=wb.id,
                priority=prio,
                alert_type="seasonal_water_spread_anomaly",
                reason=latest_anom["reason"],
                evidence_summary=(
                    f"Latest area {cd.get('comparison_area_km2', 0):.2f} km² vs seasonal median "
                    f"{cd.get('seasonal_median_km2', 0):.2f} km² ({cd.get('seasonal_deviation_pct', 0):+.1f}%). "
                    f"Rainfall anomaly: {rain_ctx.get('rainfall_anomaly_pct', 0):+.1f}%."
                ),
                recommended_action="Conduct field verification of water spread, inflow channels, and shoreline condition.",
                observation_date=datetime.fromisoformat(obs_dicts[-1]["observation_date"]),
                status="open",
                rule_id="RULE-SEASONAL-VAR-01",
            )
            db.add(alert)
            db.flush()

            if prio == "high":
                db.add(
                    models.InspectionAssignment(
                        water_body_id=wb.id,
                        alert_id=alert.id,
                        assigned_to="District Field Hydrologist (Demo)",
                        priority="high",
                        objective=f"Verify reduced surface water extent and boundary-zone land-cover conditions at {wb.name}.",
                        status="scheduled",
                        due_date=datetime(2027, 1, 5, 10, 0, tzinfo=timezone.utc),
                    )
                )

        db.add(
            models.DigitalTwinSnapshot(
                water_body_id=wb.id,
                latest_area_km2=obs_dicts[-1]["water_area_km2"],
                seasonal_median_km2=cd.get("seasonal_median_km2", obs_dicts[-1]["water_area_km2"]),
                health_score=health["composite_score"],
                active_alerts=active_alert_count,
                state_json={"fill_ratio_pct": round(latest_fill * 100.0, 2), "rating": health["rating"]},
            )
        )

    # 4. Seed realistic Community Reports (clearly marked pending vs verified)
    db.add_all(
        [
            models.CommunityReport(
                water_body_id="WB-TN-007",
                category="pollution",
                title="Surface foam and floating debris near southern inlet",
                description="Observed visible froth and plastic waste accumulating along the southern stormwater drain inlet after evening showers.",
                latitude=12.9821,
                longitude=80.2215,
                reporter_alias="Velachery Civic Watch",
                status="verified",
                moderator_note="Cross-checked with field volunteer photos; scheduled for municipal desilting review.",
            ),
            models.CommunityReport(
                water_body_id="WB-TN-006",
                category="water_level",
                title="Noticeably lower shoreline than December 2025",
                description="Local farmers report water edge has receded further from the eastern bund sluice compared to last post-monsoon period.",
                latitude=12.5032,
                longitude=79.8824,
                reporter_alias="Madurantakam Farmers Collective",
                status="verified",
                moderator_note="Consistent with satellite-derived water-spread reduction trend.",
            ),
            models.CommunityReport(
                water_body_id="WB-TN-008",
                category="boundary_change",
                title="Dry vegetated patch expanding near western edge",
                description="Dense invasive shrubs and dry fill noticed along a section bordering the western service road. Needs official survey check.",
                latitude=12.9390,
                longitude=80.2078,
                reporter_alias="Anonymous Citizen",
                status="pending",
            ),
            models.CommunityReport(
                water_body_id="WB-TN-001",
                category="maintenance",
                title="Minor vegetation overgrowth along outlet channel",
                description="Routine clearing of aquatic weeds may improve smooth monsoon discharge.",
                latitude=13.0085,
                longitude=80.0680,
                reporter_alias="Resident Volunteer",
                status="pending",
            ),
        ]
    )

    db.add(
        models.AuditLog(
            actor="system_seed",
            actor_role="system",
            action="INITIALIZE_DEMO_DATASET",
            entity_type="database",
            entity_id="eriwatch_tn_v1",
            details={"water_bodies": len(WATER_BODIES_SPEC), "months_per_body": len(months_seq), "data_mode": "demonstration"},
        )
    )
    db.commit()
