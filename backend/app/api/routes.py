"""Complete REST API router for all 14 ERIWATCH AI functional modules."""

import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user, require_roles
from app.core.config import settings
from app.core.security import create_access_token, verify_password
from app.db import models
from app.db.session import get_db
from app.intelligence.anomaly_detector import detect_anomalies
from app.intelligence.cdse_client import get_cdse_status, search_sentinel2_products
from app.intelligence.change_detection import analyze_temporal_changes
from app.intelligence.connectivity_engine import compute_lake_connectivity
from app.intelligence.encroachment_analyzer import screen_boundary_changes
from app.intelligence.explainability_engine import build_model_explanation
from app.intelligence.geospatial_engine import haversine_distance_km, validate_coordinates
from app.intelligence.health_index import DEFAULT_WEIGHTS, compute_health_index
from app.intelligence.hydrology_data import BASIN_META, MONITORING_STATIONS, RIVER_SEGMENTS
from app.intelligence.intelligence_agent import run_investigation_agent
from app.intelligence.rainfall_analyzer import analyze_rainfall_context
from app.intelligence.satellite_processor import (
    SENTINEL2_BAND_SPEC,
    compare_two_scenes,
    process_satellite_scene,
)
from app.intelligence.water_forecaster import generate_water_forecast
from app.intelligence.water_quality_analyzer import summarize_water_quality_proxies

router = APIRouter()


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def _obs_to_dict(o: models.WaterSpreadObservation) -> Dict[str, Any]:
    return {
        "id": o.id,
        "water_body_id": o.water_body_id,
        "scene_id": o.scene_id,
        "observation_date": _iso(o.observation_date),
        "water_area_km2": o.water_area_km2,
        "fill_ratio_pct": o.fill_ratio_pct,
        "ndwi_mean": o.ndwi_mean,
        "mndwi_mean": o.mndwi_mean,
        "ndwi_threshold": o.ndwi_threshold,
        "mndwi_threshold": o.mndwi_threshold,
        "cloud_cover_pct": o.cloud_cover_pct,
        "turbidity_proxy": o.turbidity_proxy,
        "vegetation_proxy": o.vegetation_proxy,
        "algal_proxy": o.algal_proxy,
        "reliability_score": o.reliability_score,
        "data_source_type": o.data_source_type,
        "method": o.method,
    }


def _rain_to_dict(r: models.RainfallObservation) -> Dict[str, Any]:
    return {
        "id": r.id,
        "observation_date": _iso(r.observation_date),
        "rainfall_mm": r.rainfall_mm,
        "seasonal_normal_mm": r.seasonal_normal_mm,
        "source": r.source,
        "data_source_type": r.data_source_type,
    }


# ---------- Schemas ----------

class LoginRequest(BaseModel):
    email: str
    password: str


class HealthWeightsRequest(BaseModel):
    weights: Dict[str, float]


class SatelliteProcessRequest(BaseModel):
    ndwi_threshold: Optional[float] = Field(default=None, ge=-0.8, le=0.8)
    mndwi_threshold: Optional[float] = Field(default=None, ge=-0.8, le=0.8)


class AlertStatusUpdate(BaseModel):
    status: Literal["open", "acknowledged", "inspecting", "resolved"]


class CommunityModerationUpdate(BaseModel):
    status: Literal["pending", "verified", "dismissed", "duplicate"]
    moderator_note: Optional[str] = None


class InspectionCreateRequest(BaseModel):
    water_body_id: str
    alert_id: Optional[int] = None
    assigned_to: str
    priority: Literal["low", "medium", "high"] = "medium"
    objective: str
    due_date: Optional[str] = None


class InspectionStatusUpdate(BaseModel):
    status: Literal["scheduled", "in_progress", "completed", "cancelled"]
    field_notes: Optional[str] = None
    observed_condition: Optional[str] = None
    verified_issue: bool = False


class WaterBodyStatusUpdate(BaseModel):
    monitoring_status: Literal["active", "paused", "archived"]


class WatershedInvestigateRequest(BaseModel):
    target_type: Literal["watershed", "lake", "river"]
    target_id: str


# ---------- Auth ----------

@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == payload.email.strip().lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    token = create_access_token(subject=str(user.id), role=user.role, email=user.email)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "organization": user.organization,
        },
    }


@router.get("/auth/me")
def get_me(user: Optional[models.User] = Depends(get_optional_user)):
    if not user:
        return {"authenticated": False, "user": None}
    return {
        "authenticated": True,
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "organization": user.organization,
        },
    }


# ---------- Command Center ----------

@router.get("/dashboard/summary")
def get_dashboard_summary(db: Session = Depends(get_db)):
    total_inventory_wb = db.query(models.WaterBody).count()
    water_bodies = (
        db.query(models.WaterBody)
        .filter(models.WaterBody.provenance_type == "demonstration")
        .order_by(models.WaterBody.id.asc())
        .all()
    )
    total_wb = len(water_bodies)
    total_obs = db.query(models.WaterSpreadObservation).count()
    total_scenes = db.query(models.SatelliteScene).count()
    open_alerts = db.query(models.Alert).filter(models.Alert.status.in_(["open", "acknowledged", "inspecting"])).all()
    high_priority = [a for a in open_alerts if a.priority == "high"]

    total_ref_area = sum(wb.reference_area_km2 for wb in water_bodies)
    latest_total_area = 0.0
    health_scores = []
    wb_summaries = []

    for wb in water_bodies:
        latest_obs = (
            db.query(models.WaterSpreadObservation)
            .filter(models.WaterSpreadObservation.water_body_id == wb.id)
            .order_by(desc(models.WaterSpreadObservation.observation_date))
            .first()
        )
        latest_health = (
            db.query(models.WaterHealthAssessment)
            .filter(models.WaterHealthAssessment.water_body_id == wb.id)
            .order_by(desc(models.WaterHealthAssessment.assessment_date))
            .first()
        )
        latest_cd = (
            db.query(models.ChangeDetectionResult)
            .filter(models.ChangeDetectionResult.water_body_id == wb.id)
            .order_by(desc(models.ChangeDetectionResult.created_at))
            .first()
        )
        if latest_obs:
            latest_total_area += latest_obs.water_area_km2
        if latest_health:
            health_scores.append(latest_health.composite_score)

        wb_summaries.append({
            "id": wb.id,
            "name": wb.name,
            "district": wb.district,
            "category": wb.category,
            "latitude": wb.latitude,
            "longitude": wb.longitude,
            "reference_area_km2": wb.reference_area_km2,
            "latest_area_km2": latest_obs.water_area_km2 if latest_obs else None,
            "fill_ratio_pct": latest_obs.fill_ratio_pct if latest_obs else None,
            "health_score": latest_health.composite_score if latest_health else None,
            "health_rating": latest_health.rating if latest_health else None,
            "delta_pct": latest_cd.delta_pct if latest_cd else 0.0,
            "change_type": latest_cd.change_type if latest_cd else "stable",
            "data_source_type": wb.data_source_type,
        })

    # Basin-wide monthly aggregate series for overview chart
    all_obs = db.query(models.WaterSpreadObservation).order_by(models.WaterSpreadObservation.observation_date.asc()).all()
    monthly_totals: Dict[str, float] = {}
    for o in all_obs:
        ym = o.observation_date.strftime("%Y-%m")
        monthly_totals[ym] = round(monthly_totals.get(ym, 0.0) + o.water_area_km2, 2)
    aggregate_series = [{"month": k, "total_area_km2": v} for k, v in sorted(monthly_totals.items())]

    recent_reports = (
        db.query(models.CommunityReport)
        .order_by(desc(models.CommunityReport.created_at))
        .limit(5)
        .all()
    )
    recent_audits = (
        db.query(models.AuditLog)
        .order_by(desc(models.AuditLog.created_at))
        .limit(6)
        .all()
    )

    return {
        "data_mode": settings.DATA_MODE,
        "data_disclaimer": "All seeded observations belong to a clearly labeled Tamil Nadu demonstration dataset with synthetic Sentinel-2-structured test rasters.",
        "kpis": {
            "total_water_bodies": total_wb,
            "total_inventory_water_bodies": total_inventory_wb,
            "total_satellite_observations": total_obs,
            "total_scenes": total_scenes,
            "total_reference_area_km2": round(total_ref_area, 2),
            "latest_total_spread_km2": round(latest_total_area, 2),
            "aggregate_fill_pct": round((latest_total_area / total_ref_area * 100.0) if total_ref_area else 0.0, 1),
            "avg_health_score": round(sum(health_scores) / len(health_scores), 1) if health_scores else 0.0,
            "open_alerts": len(open_alerts),
            "high_priority_inspections": len(high_priority),
            "pending_community_reports": db.query(models.CommunityReport).filter(models.CommunityReport.status == "pending").count(),
            "investigations_generated": db.query(models.InvestigationReport).count(),
        },
        "water_bodies": wb_summaries,
        "aggregate_series": aggregate_series,
        "recent_community_reports": [
            {
                "id": r.id,
                "water_body_id": r.water_body_id,
                "category": r.category,
                "title": r.title,
                "status": r.status,
                "created_at": _iso(r.created_at),
            }
            for r in recent_reports
        ],
        "recent_activity": [
            {
                "id": log.id,
                "actor": log.actor,
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "created_at": _iso(log.created_at),
            }
            for log in recent_audits
        ],
    }


# ---------- Water Bodies & Map & Digital Twin ----------

@router.get("/water-bodies")
def list_water_bodies(
    district: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    monitored_only: bool = Query(default=True),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    query = db.query(models.WaterBody)
    if monitored_only:
        query = query.filter(models.WaterBody.provenance_type == "demonstration")
    if district:
        query = query.filter(models.WaterBody.district.ilike(f"%{district}%"))
    if category:
        query = query.filter(models.WaterBody.category == category)
    if search:
        query = query.filter(models.WaterBody.name.ilike(f"%{search}%"))
    bodies = query.order_by(models.WaterBody.id.asc()).limit(limit).all()

    results = []
    for wb in bodies:
        boundary = (
            db.query(models.WaterBodyBoundary)
            .filter(models.WaterBodyBoundary.water_body_id == wb.id, models.WaterBodyBoundary.is_active.is_(True))
            .first()
        )
        latest_obs = (
            db.query(models.WaterSpreadObservation)
            .filter(models.WaterSpreadObservation.water_body_id == wb.id)
            .order_by(desc(models.WaterSpreadObservation.observation_date))
            .first()
        )
        latest_health = (
            db.query(models.WaterHealthAssessment)
            .filter(models.WaterHealthAssessment.water_body_id == wb.id)
            .order_by(desc(models.WaterHealthAssessment.assessment_date))
            .first()
        )
        latest_anom = (
            db.query(models.AnomalyResult)
            .filter(models.AnomalyResult.water_body_id == wb.id)
            .order_by(desc(models.AnomalyResult.observation_date))
            .first()
        )
        open_alerts_count = (
            db.query(models.Alert)
            .filter(models.Alert.water_body_id == wb.id, models.Alert.status != "resolved")
            .count()
        )
        results.append({
            "id": wb.id,
            "name": wb.name,
            "district": wb.district,
            "state": wb.state,
            "basin": wb.basin,
            "category": wb.category,
            "latitude": wb.latitude,
            "longitude": wb.longitude,
            "reference_area_km2": wb.reference_area_km2,
            "elevation_m": wb.elevation_m,
            "primary_use": wb.primary_use,
            "monitoring_status": wb.monitoring_status,
            "data_source_type": wb.data_source_type,
            "boundary_geojson": boundary.geojson if boundary else None,
            "catchment_geojson": wb.catchment_geojson,
            "catchment_area_km2": wb.catchment_area_km2,
            "latest_observation": _obs_to_dict(latest_obs) if latest_obs else None,
            "health_score": latest_health.composite_score if latest_health else None,
            "health_rating": latest_health.rating if latest_health else None,
            "is_anomalous": latest_anom.is_anomaly if latest_anom else False,
            "anomaly_severity": latest_anom.severity if latest_anom else "low",
            "open_alerts": open_alerts_count,
        })
    return results


@router.get("/water-bodies/{water_body_id}/digital-twin")
def get_digital_twin(water_body_id: str, db: Session = Depends(get_db)):
    wb = db.query(models.WaterBody).filter(models.WaterBody.id == water_body_id).first()
    if not wb:
        raise HTTPException(status_code=404, detail="Water body not found.")

    boundary = (
        db.query(models.WaterBodyBoundary)
        .filter(models.WaterBodyBoundary.water_body_id == wb.id, models.WaterBodyBoundary.is_active.is_(True))
        .first()
    )
    obs_rows = (
        db.query(models.WaterSpreadObservation)
        .filter(models.WaterSpreadObservation.water_body_id == wb.id)
        .order_by(models.WaterSpreadObservation.observation_date.asc())
        .all()
    )
    rain_rows = (
        db.query(models.RainfallObservation)
        .filter(models.RainfallObservation.water_body_id == wb.id)
        .order_by(models.RainfallObservation.observation_date.asc())
        .all()
    )
    anom_rows = (
        db.query(models.AnomalyResult)
        .filter(models.AnomalyResult.water_body_id == wb.id)
        .order_by(desc(models.AnomalyResult.observation_date))
        .all()
    )
    forecast_rows = (
        db.query(models.ForecastResult)
        .filter(models.ForecastResult.water_body_id == wb.id)
        .order_by(models.ForecastResult.target_date.asc())
        .all()
    )
    health = (
        db.query(models.WaterHealthAssessment)
        .filter(models.WaterHealthAssessment.water_body_id == wb.id)
        .order_by(desc(models.WaterHealthAssessment.assessment_date))
        .first()
    )
    reports = (
        db.query(models.CommunityReport)
        .filter(models.CommunityReport.water_body_id == wb.id)
        .order_by(desc(models.CommunityReport.created_at))
        .all()
    )
    alerts = (
        db.query(models.Alert)
        .filter(models.Alert.water_body_id == wb.id)
        .order_by(desc(models.Alert.created_at))
        .all()
    )
    inspections = (
        db.query(models.InspectionAssignment)
        .filter(models.InspectionAssignment.water_body_id == wb.id)
        .order_by(desc(models.InspectionAssignment.created_at))
        .all()
    )

    obs_dicts = [_obs_to_dict(o) for o in obs_rows]
    rain_dicts = [_rain_to_dict(r) for r in rain_rows]
    change_res = analyze_temporal_changes(obs_dicts)
    rain_ctx = analyze_rainfall_context(rain_dicts, obs_dicts)
    wq = summarize_water_quality_proxies(obs_dicts)
    enc = screen_boundary_changes(obs_dicts, wb.reference_area_km2)

    return {
        "profile": {
            "id": wb.id,
            "name": wb.name,
            "district": wb.district,
            "state": wb.state,
            "basin": wb.basin,
            "category": wb.category,
            "latitude": wb.latitude,
            "longitude": wb.longitude,
            "reference_area_km2": wb.reference_area_km2,
            "elevation_m": wb.elevation_m,
            "primary_use": wb.primary_use,
            "monitoring_status": wb.monitoring_status,
            "data_source_type": wb.data_source_type,
            "source_notes": wb.source_notes,
            "catchment_area_km2": wb.catchment_area_km2,
            "boundary_geojson": boundary.geojson if boundary else None,
            "catchment_geojson": wb.catchment_geojson,
            "boundary_area_km2": boundary.area_km2 if boundary else wb.reference_area_km2,
            "boundary_perimeter_km": boundary.perimeter_km if boundary else 0.0,
        },
        "observations": obs_dicts,
        "rainfall": rain_dicts,
        "change_detection": change_res,
        "rainfall_context": rain_ctx,
        "water_quality_proxies": wq,
        "encroachment_screening": enc,
        "health_index": {
            "composite_score": health.composite_score,
            "rating": health.rating,
            "component_scores": health.component_scores,
            "weights_used": health.weights_used,
            "methodology_note": health.methodology_note,
        } if health else None,
        "anomalies": [
            {
                "id": a.id,
                "observation_date": _iso(a.observation_date),
                "is_anomaly": a.is_anomaly,
                "anomaly_score": a.anomaly_score,
                "seasonal_z_score": a.seasonal_z_score,
                "severity": a.severity,
                "reason": a.reason,
                "feature_contributions": a.feature_contributions,
                "model_version": a.model_version,
            }
            for a in anom_rows
        ],
        "forecasts": [
            {
                "target_date": _iso(f.target_date),
                "horizon_months": f.horizon_months,
                "predicted_area_km2": f.predicted_area_km2,
                "lower_bound_km2": f.lower_bound_km2,
                "upper_bound_km2": f.upper_bound_km2,
                "model_name": f.model_name,
                "model_version": f.model_version,
                "is_experimental": f.is_experimental,
                "metrics": f.metrics_json,
                "confidence_note": f.confidence_note,
            }
            for f in forecast_rows
        ],
        "community_reports": [
            {
                "id": c.id,
                "category": c.category,
                "title": c.title,
                "description": c.description,
                "latitude": c.latitude,
                "longitude": c.longitude,
                "reporter_alias": c.reporter_alias,
                "status": c.status,
                "created_at": _iso(c.created_at),
            }
            for c in reports
        ],
        "alerts": [
            {
                "id": al.id,
                "priority": al.priority,
                "alert_type": al.alert_type,
                "reason": al.reason,
                "evidence_summary": al.evidence_summary,
                "recommended_action": al.recommended_action,
                "observation_date": _iso(al.observation_date),
                "status": al.status,
                "rule_id": al.rule_id,
            }
            for al in alerts
        ],
        "inspections": [
            {
                "id": ins.id,
                "assigned_to": ins.assigned_to,
                "priority": ins.priority,
                "objective": ins.objective,
                "status": ins.status,
                "due_date": _iso(ins.due_date),
            }
            for ins in inspections
        ],
    }


# ---------- Satellite Intelligence ----------

@router.get("/satellite/band-spec")
def get_band_spec():
    return {
        "platform": "Copernicus Sentinel-2 L2A",
        "formulas": {
            "NDWI": "(Green - NIR) / (Green + NIR) = (B03 - B08) / (B03 + B08)",
            "MNDWI": "(Green - SWIR1) / (Green + SWIR1) = (B03 - B11) / (B03 + B11)",
        },
        "bands": SENTINEL2_BAND_SPEC,
        "measurement_caveat": "Optical water indices quantify horizontal water-spread extent ONLY. Water level, depth, and volume cannot be accurately measured from optical imagery alone.",
    }


@router.get("/satellite/cdse/status")
def cdse_integration_status():
    return get_cdse_status()


@router.get("/satellite/cdse/search")
def cdse_catalogue_search(
    water_body_id: str,
    start_date: str = Query(default="2025-10-01"),
    end_date: str = Query(default="2026-12-28"),
    max_cloud_pct: float = Query(default=30.0, ge=0.0, le=100.0),
    db: Session = Depends(get_db),
):
    wb = db.query(models.WaterBody).filter(models.WaterBody.id == water_body_id).first()
    if not wb:
        raise HTTPException(status_code=404, detail=f"Water body '{water_body_id}' not found.")
    result = search_sentinel2_products(wb.latitude, wb.longitude, start_date, end_date, max_cloud_pct)
    result["water_body_id"] = wb.id
    result["water_body_name"] = wb.name
    return result


@router.get("/satellite/scenes")
def list_scenes(water_body_id: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(models.SatelliteScene)
    if water_body_id:
        q = q.filter(models.SatelliteScene.water_body_id == water_body_id)
    scenes = q.order_by(desc(models.SatelliteScene.acquisition_date)).all()
    return [
        {
            "id": s.id,
            "water_body_id": s.water_body_id,
            "platform": s.platform,
            "product_level": s.product_level,
            "tile_id": s.tile_id,
            "acquisition_date": _iso(s.acquisition_date),
            "cloud_cover_pct": s.cloud_cover_pct,
            "shadow_cover_pct": s.shadow_cover_pct,
            "quality_flag": s.quality_flag,
            "bands_used": s.bands_used,
            "resolution_m": s.resolution_m,
            "data_source_type": s.data_source_type,
            "has_raster_file": bool(s.scene_file_path),
            "scene_file_path": s.scene_file_path,
        }
        for s in scenes
    ]


@router.post("/satellite/scenes/{scene_id}/process")
def process_scene(
    scene_id: str,
    payload: SatelliteProcessRequest = SatelliteProcessRequest(),
    db: Session = Depends(get_db),
):
    scene = db.query(models.SatelliteScene).filter(models.SatelliteScene.id == scene_id).first()
    if not scene or not scene.scene_file_path:
        raise HTTPException(status_code=404, detail="Processable test raster scene not found for this scene ID.")
    scene_path = settings.SCENES_DIR / scene.scene_file_path
    if not scene_path.exists():
        raise HTTPException(status_code=404, detail=f"Raster file missing on disk: {scene.scene_file_path}")
    result = process_satellite_scene(
        scene_path,
        ndwi_threshold=payload.ndwi_threshold,
        mndwi_threshold=payload.mndwi_threshold,
    )
    result["scene_id"] = scene.id
    result["water_body_id"] = scene.water_body_id
    result["acquisition_date"] = _iso(scene.acquisition_date)
    result["data_source_type"] = "synthetic_test_raster"
    return result


@router.get("/satellite/compare")
def compare_scenes(
    water_body_id: str,
    ndwi_threshold: Optional[float] = Query(default=None, ge=-0.8, le=0.8),
    mndwi_threshold: Optional[float] = Query(default=None, ge=-0.8, le=0.8),
    db: Session = Depends(get_db),
):
    raster_scenes = (
        db.query(models.SatelliteScene)
        .filter(
            models.SatelliteScene.water_body_id == water_body_id,
            models.SatelliteScene.scene_file_path.isnot(None),
        )
        .order_by(models.SatelliteScene.acquisition_date.asc())
        .all()
    )
    if len(raster_scenes) < 2:
        raise HTTPException(status_code=404, detail="Need at least two raster test scenes for comparison.")

    base_res = process_satellite_scene(settings.SCENES_DIR / raster_scenes[0].scene_file_path, ndwi_threshold, mndwi_threshold)
    comp_res = process_satellite_scene(settings.SCENES_DIR / raster_scenes[-1].scene_file_path, ndwi_threshold, mndwi_threshold)
    diff = compare_two_scenes(base_res, comp_res)
    return {
        "water_body_id": water_body_id,
        "data_source_type": "synthetic_test_raster",
        "baseline_date": _iso(raster_scenes[0].acquisition_date),
        "comparison_date": _iso(raster_scenes[-1].acquisition_date),
        "baseline": base_res,
        "comparison": comp_res,
        "comparison_diff": diff,
    }


# ---------- Change Detection, ML Predictions, Encroachment, Quality, Health ----------

@router.get("/change-detection/{water_body_id}")
def get_change_detection(
    water_body_id: str,
    baseline_date: Optional[str] = Query(default=None),
    comparison_date: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    obs_rows = (
        db.query(models.WaterSpreadObservation)
        .filter(models.WaterSpreadObservation.water_body_id == water_body_id)
        .order_by(models.WaterSpreadObservation.observation_date.asc())
        .all()
    )
    if not obs_rows:
        raise HTTPException(status_code=404, detail="No observations found.")
    obs_dicts = [_obs_to_dict(o) for o in obs_rows]
    return {
        "water_body_id": water_body_id,
        "analysis": analyze_temporal_changes(obs_dicts, baseline_date, comparison_date),
        "history": obs_dicts,
    }


@router.get("/predictions/{water_body_id}")
def get_predictions(
    water_body_id: str,
    horizon_months: int = Query(default=3, ge=1, le=6),
    db: Session = Depends(get_db),
):
    wb = db.query(models.WaterBody).filter(models.WaterBody.id == water_body_id).first()
    if not wb:
        raise HTTPException(status_code=404, detail="Water body not found.")
    obs_rows = (
        db.query(models.WaterSpreadObservation)
        .filter(models.WaterSpreadObservation.water_body_id == wb.id)
        .order_by(models.WaterSpreadObservation.observation_date.asc())
        .all()
    )
    rain_rows = (
        db.query(models.RainfallObservation)
        .filter(models.RainfallObservation.water_body_id == wb.id)
        .order_by(models.RainfallObservation.observation_date.asc())
        .all()
    )
    obs_dicts = [_obs_to_dict(o) for o in obs_rows]
    rain_dicts = [_rain_to_dict(r) for r in rain_rows]

    anomalies = detect_anomalies(obs_dicts, rain_dicts)
    forecast = generate_water_forecast(obs_dicts, rain_dicts, horizon_months, wb.reference_area_km2)
    explanation = build_model_explanation(anomalies[-1] if anomalies else {}, forecast.get("metrics"))
    return {
        "water_body_id": wb.id,
        "water_body_name": wb.name,
        "anomalies": anomalies,
        "latest_anomaly": anomalies[-1] if anomalies else None,
        "forecast": forecast,
        "explainability": explanation,
        "history": obs_dicts[-12:],
    }


@router.get("/encroachment")
def get_all_encroachment_screening(db: Session = Depends(get_db)):
    bodies = (
        db.query(models.WaterBody)
        .filter(models.WaterBody.provenance_type == "demonstration")
        .order_by(models.WaterBody.id.asc())
        .all()
    )
    out = []
    for wb in bodies:
        obs_rows = (
            db.query(models.WaterSpreadObservation)
            .filter(models.WaterSpreadObservation.water_body_id == wb.id)
            .order_by(models.WaterSpreadObservation.observation_date.asc())
            .all()
        )
        screen = screen_boundary_changes([_obs_to_dict(o) for o in obs_rows], wb.reference_area_km2)
        out.append({"water_body_id": wb.id, "name": wb.name, "district": wb.district, "screening": screen})
    return out


@router.get("/water-quality")
def get_all_water_quality(db: Session = Depends(get_db)):
    bodies = (
        db.query(models.WaterBody)
        .filter(models.WaterBody.provenance_type == "demonstration")
        .order_by(models.WaterBody.id.asc())
        .all()
    )
    out = []
    for wb in bodies:
        obs_rows = (
            db.query(models.WaterSpreadObservation)
            .filter(models.WaterSpreadObservation.water_body_id == wb.id)
            .order_by(models.WaterSpreadObservation.observation_date.asc())
            .all()
        )
        out.append({
            "water_body_id": wb.id,
            "name": wb.name,
            "district": wb.district,
            "proxies": summarize_water_quality_proxies([_obs_to_dict(o) for o in obs_rows]),
        })
    return out


@router.get("/health-index")
def get_all_health_indices(db: Session = Depends(get_db)):
    bodies = (
        db.query(models.WaterBody)
        .filter(models.WaterBody.provenance_type == "demonstration")
        .order_by(models.WaterBody.id.asc())
        .all()
    )
    out = []
    for wb in bodies:
        obs_rows = (
            db.query(models.WaterSpreadObservation)
            .filter(models.WaterSpreadObservation.water_body_id == wb.id)
            .order_by(models.WaterSpreadObservation.observation_date.asc())
            .all()
        )
        rain_rows = (
            db.query(models.RainfallObservation)
            .filter(models.RainfallObservation.water_body_id == wb.id)
            .order_by(models.RainfallObservation.observation_date.asc())
            .all()
        )
        verified_issues = (
            db.query(models.CommunityReport)
            .filter(models.CommunityReport.water_body_id == wb.id, models.CommunityReport.status == "verified")
            .count()
        )
        rain_ctx = analyze_rainfall_context([_rain_to_dict(r) for r in rain_rows], [_obs_to_dict(o) for o in obs_rows])
        h = compute_health_index([_obs_to_dict(o) for o in obs_rows], rain_ctx, wb.reference_area_km2, verified_issues)
        out.append({"water_body_id": wb.id, "name": wb.name, "district": wb.district, **h})
    return {"default_weights": DEFAULT_WEIGHTS, "items": out}


@router.post("/health-index/recalculate")
def recalculate_health_indices(payload: HealthWeightsRequest, db: Session = Depends(get_db)):
    bodies = (
        db.query(models.WaterBody)
        .filter(models.WaterBody.provenance_type == "demonstration")
        .order_by(models.WaterBody.id.asc())
        .all()
    )
    out = []
    for wb in bodies:
        obs_rows = (
            db.query(models.WaterSpreadObservation)
            .filter(models.WaterSpreadObservation.water_body_id == wb.id)
            .order_by(models.WaterSpreadObservation.observation_date.asc())
            .all()
        )
        rain_rows = (
            db.query(models.RainfallObservation)
            .filter(models.RainfallObservation.water_body_id == wb.id)
            .order_by(models.RainfallObservation.observation_date.asc())
            .all()
        )
        verified_issues = (
            db.query(models.CommunityReport)
            .filter(models.CommunityReport.water_body_id == wb.id, models.CommunityReport.status == "verified")
            .count()
        )
        rain_ctx = analyze_rainfall_context([_rain_to_dict(r) for r in rain_rows], [_obs_to_dict(o) for o in obs_rows])
        h = compute_health_index(
            [_obs_to_dict(o) for o in obs_rows], rain_ctx, wb.reference_area_km2, verified_issues, weights=payload.weights
        )
        out.append({"water_body_id": wb.id, "name": wb.name, "district": wb.district, **h})
    return {"items": out}


# ---------- Community Intelligence ----------

@router.get("/community-reports")
def list_community_reports(water_body_id: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(models.CommunityReport)
    if water_body_id:
        q = q.filter(models.CommunityReport.water_body_id == water_body_id)
    rows = q.order_by(desc(models.CommunityReport.created_at)).all()
    wb_names = {w.id: w.name for w in db.query(models.WaterBody).all()}
    return [
        {
            "id": r.id,
            "water_body_id": r.water_body_id,
            "water_body_name": wb_names.get(r.water_body_id, r.water_body_id),
            "category": r.category,
            "title": r.title,
            "description": r.description,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "photo_filename": r.photo_filename,
            "reporter_alias": r.reporter_alias,
            "status": r.status,
            "duplicate_of_id": r.duplicate_of_id,
            "moderator_note": r.moderator_note,
            "created_at": _iso(r.created_at),
        }
        for r in rows
    ]


@router.post("/community-reports", status_code=201)
async def submit_community_report(
    water_body_id: str = Form(...),
    category: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    reporter_alias: str = Form("Anonymous Citizen"),
    photo: Optional[UploadFile] = File(default=None),
    db: Session = Depends(get_db),
):
    wb = db.query(models.WaterBody).filter(models.WaterBody.id == water_body_id).first()
    if not wb:
        raise HTTPException(status_code=404, detail="Selected water body not found.")
    if not validate_coordinates(latitude, longitude):
        raise HTTPException(status_code=400, detail="Invalid latitude or longitude coordinates.")

    photo_filename = None
    if photo and photo.filename:
        allowed_ext = {".jpg", ".jpeg", ".png", ".webp"}
        ext = Path(photo.filename).suffix.lower()
        if ext not in allowed_ext:
            raise HTTPException(status_code=400, detail="Only JPG, PNG, or WEBP photo uploads are permitted.")
        content = await photo.read()
        if len(content) > 5 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Uploaded photo exceeds 5 MB limit.")
        safe_name = f"report_{secrets.token_hex(8)}{ext}"
        (settings.UPLOAD_DIR / safe_name).write_bytes(content)
        photo_filename = safe_name

    # Duplicate flagging check (within 1 km and same category)
    existing = (
        db.query(models.CommunityReport)
        .filter(models.CommunityReport.water_body_id == water_body_id, models.CommunityReport.category == category)
        .all()
    )
    dup_id = None
    for ex in existing:
        if haversine_distance_km(latitude, longitude, ex.latitude, ex.longitude) < 1.0:
            dup_id = ex.id
            break

    report = models.CommunityReport(
        water_body_id=water_body_id,
        category=category,
        title=title.strip()[:250],
        description=description.strip()[:2000],
        latitude=latitude,
        longitude=longitude,
        photo_filename=photo_filename,
        reporter_alias=(reporter_alias.strip() or "Anonymous Citizen")[:120],
        status="pending",
        duplicate_of_id=dup_id,
    )
    db.add(report)
    db.add(
        models.AuditLog(
            actor=report.reporter_alias,
            actor_role="community",
            action="SUBMIT_COMMUNITY_REPORT",
            entity_type="community_report",
            entity_id=water_body_id,
            details={"category": category, "possible_duplicate_of": dup_id},
        )
    )
    db.commit()
    db.refresh(report)
    return {
        "id": report.id,
        "status": report.status,
        "possible_duplicate_of_id": dup_id,
        "message": "Report submitted for moderator verification. Unverified reports are not treated as confirmed facts.",
    }


@router.patch("/community-reports/{report_id}/moderate")
def moderate_community_report(
    report_id: int,
    payload: CommunityModerationUpdate,
    user: models.User = Depends(require_roles("authority", "analyst")),
    db: Session = Depends(get_db),
):
    report = db.query(models.CommunityReport).filter(models.CommunityReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Community report not found.")
    report.status = payload.status
    report.moderator_note = payload.moderator_note
    db.add(
        models.AuditLog(
            actor=user.email,
            actor_role=user.role,
            action="MODERATE_COMMUNITY_REPORT",
            entity_type="community_report",
            entity_id=str(report.id),
            details={"new_status": payload.status},
        )
    )
    db.commit()
    return {"id": report.id, "status": report.status, "moderator_note": report.moderator_note}


# ---------- AI Investigation Agent & Reports ----------

@router.post("/investigations/{water_body_id}/run", status_code=201)
def trigger_investigation(
    water_body_id: str,
    user: Optional[models.User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    actor = user.email if user else "demo_analyst"
    try:
        report = run_investigation_agent(db, water_body_id, generated_by=actor)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return _serialize_investigation(report)


@router.get("/investigations")
def list_investigations(water_body_id: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(models.InvestigationReport)
    if water_body_id:
        q = q.filter(models.InvestigationReport.water_body_id == water_body_id)
    rows = q.order_by(desc(models.InvestigationReport.created_at)).all()
    return [_serialize_investigation(r) for r in rows]


@router.get("/investigations/{report_id}")
def get_investigation(report_id: int, db: Session = Depends(get_db)):
    r = db.query(models.InvestigationReport).filter(models.InvestigationReport.id == report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Investigation report not found.")
    return _serialize_investigation(r)


@router.get("/investigations/{report_id}/export", response_class=PlainTextResponse)
def export_investigation_markdown(report_id: int, db: Session = Depends(get_db)):
    r = db.query(models.InvestigationReport).filter(models.InvestigationReport.id == report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Investigation report not found.")
    ev_lines = "\n".join(f"- **[{e.source_type.upper()}] {e.source_ref}**: {e.summary}" for e in r.evidence_items)
    trace_lines = "\n".join(f"- `{t['tool']}` — {t['result_summary']}" for t in (r.tool_trace or []))
    md = f"""# {r.title}

**Report ID:** #{r.id}  
**Water Body ID:** {r.water_body_id}  
**Priority Level:** {r.priority_level.upper()}  
**Agent Version:** {r.agent_version}  
**Generated At:** {_iso(r.created_at)}  

## Observation
{r.observation_summary}

## Supporting Evidence
{ev_lines or '- No evidence records attached.'}

## AI Assessment
{r.ai_assessment}

## Recommended Action
{r.recommended_action}

## Uncertainty & Limitations
{r.uncertainty_statement}

## Auditable Tool Trace
{trace_lines or '- No tool trace recorded.'}
"""
    return PlainTextResponse(content=md, media_type="text/markdown")


def _serialize_investigation(r: models.InvestigationReport) -> Dict[str, Any]:
    return {
        "id": r.id,
        "water_body_id": r.water_body_id,
        "title": r.title,
        "observation_summary": r.observation_summary,
        "ai_assessment": r.ai_assessment,
        "recommended_action": r.recommended_action,
        "uncertainty_statement": r.uncertainty_statement,
        "priority_level": r.priority_level,
        "tool_trace": r.tool_trace,
        "structured_payload": r.structured_payload,
        "agent_version": r.agent_version,
        "generated_by": r.generated_by,
        "created_at": _iso(r.created_at),
        "evidence": [
            {
                "id": e.id,
                "source_type": e.source_type,
                "source_ref": e.source_ref,
                "summary": e.summary,
                "value_json": e.value_json,
            }
            for e in r.evidence_items
        ],
    }


# ---------- Alerts & Inspections ----------

@router.get("/alerts")
def list_alerts(db: Session = Depends(get_db)):
    wb_map = {w.id: w for w in db.query(models.WaterBody).all()}
    rows = db.query(models.Alert).order_by(desc(models.Alert.created_at)).all()
    prio_rank = {"high": 0, "medium": 1, "low": 2}
    rows.sort(key=lambda a: (prio_rank.get(a.priority, 3), a.status == "resolved"))
    return [
        {
            "id": a.id,
            "water_body_id": a.water_body_id,
            "water_body_name": wb_map[a.water_body_id].name if a.water_body_id in wb_map else a.water_body_id,
            "district": wb_map[a.water_body_id].district if a.water_body_id in wb_map else "",
            "priority": a.priority,
            "alert_type": a.alert_type,
            "reason": a.reason,
            "evidence_summary": a.evidence_summary,
            "recommended_action": a.recommended_action,
            "observation_date": _iso(a.observation_date),
            "status": a.status,
            "rule_id": a.rule_id,
            "created_at": _iso(a.created_at),
        }
        for a in rows
    ]


@router.patch("/alerts/{alert_id}")
def update_alert_status(
    alert_id: int,
    payload: AlertStatusUpdate,
    user: models.User = Depends(require_roles("authority", "analyst")),
    db: Session = Depends(get_db),
):
    a = db.query(models.Alert).filter(models.Alert.id == alert_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Alert not found.")
    a.status = payload.status
    db.add(
        models.AuditLog(
            actor=user.email,
            actor_role=user.role,
            action="UPDATE_ALERT_STATUS",
            entity_type="alert",
            entity_id=str(a.id),
            details={"status": payload.status},
        )
    )
    db.commit()
    return {"id": a.id, "status": a.status}


@router.get("/inspections")
def list_inspections(db: Session = Depends(get_db)):
    wb_map = {w.id: w.name for w in db.query(models.WaterBody).all()}
    rows = db.query(models.InspectionAssignment).order_by(desc(models.InspectionAssignment.created_at)).all()
    return [
        {
            "id": i.id,
            "water_body_id": i.water_body_id,
            "water_body_name": wb_map.get(i.water_body_id, i.water_body_id),
            "alert_id": i.alert_id,
            "assigned_to": i.assigned_to,
            "priority": i.priority,
            "objective": i.objective,
            "status": i.status,
            "due_date": _iso(i.due_date),
            "records": [
                {
                    "id": rec.id,
                    "inspector_name": rec.inspector_name,
                    "field_notes": rec.field_notes,
                    "observed_condition": rec.observed_condition,
                    "verified_issue": rec.verified_issue,
                    "inspected_at": _iso(rec.inspected_at),
                }
                for rec in i.records
            ],
        }
        for i in rows
    ]


@router.post("/inspections", status_code=201)
def create_inspection(
    payload: InspectionCreateRequest,
    user: models.User = Depends(require_roles("authority", "analyst")),
    db: Session = Depends(get_db),
):
    due = datetime.fromisoformat(payload.due_date.replace("Z", "+00:00")) if payload.due_date else None
    ins = models.InspectionAssignment(
        water_body_id=payload.water_body_id,
        alert_id=payload.alert_id,
        assigned_to=payload.assigned_to,
        priority=payload.priority,
        objective=payload.objective,
        status="scheduled",
        due_date=due,
    )
    db.add(ins)
    db.add(
        models.AuditLog(
            actor=user.email,
            actor_role=user.role,
            action="ASSIGN_INSPECTION",
            entity_type="inspection",
            entity_id=payload.water_body_id,
            details={"assigned_to": payload.assigned_to, "priority": payload.priority},
        )
    )
    db.commit()
    db.refresh(ins)
    return {"id": ins.id, "status": ins.status}


@router.patch("/inspections/{inspection_id}")
def update_inspection(
    inspection_id: int,
    payload: InspectionStatusUpdate,
    user: models.User = Depends(require_roles("authority", "analyst")),
    db: Session = Depends(get_db),
):
    ins = db.query(models.InspectionAssignment).filter(models.InspectionAssignment.id == inspection_id).first()
    if not ins:
        raise HTTPException(status_code=404, detail="Inspection assignment not found.")
    ins.status = payload.status
    if payload.field_notes:
        db.add(
            models.InspectionRecord(
                assignment_id=ins.id,
                inspector_name=user.full_name,
                field_notes=payload.field_notes,
                observed_condition=payload.observed_condition or "verified",
                verified_issue=payload.verified_issue,
            )
        )
    db.add(
        models.AuditLog(
            actor=user.email,
            actor_role=user.role,
            action="UPDATE_INSPECTION",
            entity_type="inspection",
            entity_id=str(ins.id),
            details={"status": payload.status},
        )
    )
    db.commit()
    return {"id": ins.id, "status": ins.status}


# ---------- Watershed Intelligence ----------

@router.get("/watershed/overview")
def get_watershed_overview(db: Session = Depends(get_db)):
    bodies = (
        db.query(models.WaterBody)
        .filter(models.WaterBody.provenance_type == "demonstration")
        .order_by(models.WaterBody.basin.asc())
        .all()
    )
    basins: Dict[str, List[Dict[str, Any]]] = {}
    for wb in bodies:
        rain_rows = (
            db.query(models.RainfallObservation)
            .filter(models.RainfallObservation.water_body_id == wb.id)
            .order_by(desc(models.RainfallObservation.observation_date))
            .limit(3)
            .all()
        )
        cum_rain = round(sum(r.rainfall_mm for r in rain_rows), 1)
        cum_norm = round(sum(r.seasonal_normal_mm for r in rain_rows), 1)
        entry = {
            "id": wb.id,
            "name": wb.name,
            "district": wb.district,
            "category": wb.category,
            "latitude": wb.latitude,
            "longitude": wb.longitude,
            "reference_area_km2": wb.reference_area_km2,
            "catchment_area_km2": wb.catchment_area_km2,
            "catchment_geojson": wb.catchment_geojson,
            "recent_3m_rainfall_mm": cum_rain,
            "recent_3m_normal_mm": cum_norm,
        }
        basins.setdefault(wb.basin, []).append(entry)

    return {
        "basins": [
            {
                "basin": name,
                "water_body_count": len(items),
                "total_catchment_km2": round(sum(i["catchment_area_km2"] or 0 for i in items), 2),
                "total_reference_water_km2": round(sum(i["reference_area_km2"] for i in items), 2),
                "water_bodies": items,
            }
            for name, items in basins.items()
        ],
        "disclaimer": "Simplified catchment envelopes for contextual monitoring only. Detailed hydrological runoff modeling requires high-resolution DEM, soil, and drainage network datasets.",
    }


@router.get("/watershed/intelligence")
def get_watershed_intelligence(db: Session = Depends(get_db)):
    """Comprehensive Hydrological Intelligence Centre payload.

    Preserves honest provenance: demonstration time series and schematic river alignments
    are clearly labeled, and unmeasured river flow/water-level fields remain `None`.
    """
    bodies = (
        db.query(models.WaterBody)
        .filter(models.WaterBody.provenance_type == "demonstration")
        .order_by(models.WaterBody.basin.asc(), models.WaterBody.id.asc())
        .all()
    )
    all_alerts = db.query(models.Alert).order_by(desc(models.Alert.created_at)).all()
    all_reports = db.query(models.CommunityReport).order_by(desc(models.CommunityReport.created_at)).all()
    all_inspections = db.query(models.InspectionAssignment).order_by(desc(models.InspectionAssignment.created_at)).all()

    basins_map: Dict[str, List[Dict[str, Any]]] = {}
    basin_monthly_rain: Dict[str, Dict[str, Dict[str, float]]] = {}
    basin_monthly_area: Dict[str, Dict[str, float]] = {}

    alert_pins: List[Dict[str, Any]] = []
    community_pins: List[Dict[str, Any]] = []

    wb_by_id = {w.id: w for w in bodies}

    for al in all_alerts:
        if al.status == "resolved":
            continue
        wb = wb_by_id.get(al.water_body_id)
        if wb:
            alert_pins.append({
                "id": al.id,
                "water_body_id": wb.id,
                "water_body_name": wb.name,
                "basin": wb.basin,
                "latitude": wb.latitude + 0.004,
                "longitude": wb.longitude - 0.004,
                "priority": al.priority,
                "reason": al.reason,
                "observation_date": _iso(al.observation_date),
                "rule_id": al.rule_id,
            })

    for rep in all_reports:
        wb = wb_by_id.get(rep.water_body_id)
        community_pins.append({
            "id": rep.id,
            "water_body_id": rep.water_body_id,
            "basin": wb.basin if wb else "",
            "title": rep.title,
            "category": rep.category,
            "status": rep.status,
            "latitude": rep.latitude,
            "longitude": rep.longitude,
            "created_at": _iso(rep.created_at),
        })

    for wb in bodies:
        boundary = (
            db.query(models.WaterBodyBoundary)
            .filter(models.WaterBodyBoundary.water_body_id == wb.id, models.WaterBodyBoundary.is_active.is_(True))
            .first()
        )
        obs_rows = (
            db.query(models.WaterSpreadObservation)
            .filter(models.WaterSpreadObservation.water_body_id == wb.id)
            .order_by(models.WaterSpreadObservation.observation_date.asc())
            .all()
        )
        rain_rows = (
            db.query(models.RainfallObservation)
            .filter(models.RainfallObservation.water_body_id == wb.id)
            .order_by(models.RainfallObservation.observation_date.asc())
            .all()
        )
        health = (
            db.query(models.WaterHealthAssessment)
            .filter(models.WaterHealthAssessment.water_body_id == wb.id)
            .order_by(desc(models.WaterHealthAssessment.assessment_date))
            .first()
        )
        latest_anom = (
            db.query(models.AnomalyResult)
            .filter(models.AnomalyResult.water_body_id == wb.id)
            .order_by(desc(models.AnomalyResult.observation_date))
            .first()
        )

        obs_dicts = [_obs_to_dict(o) for o in obs_rows]
        rain_dicts = [_rain_to_dict(r) for r in rain_rows]
        change_res = analyze_temporal_changes(obs_dicts)
        rain_ctx = analyze_rainfall_context(rain_dicts, obs_dicts)

        areas = [float(o.water_area_km2) for o in obs_rows]
        hist_min = round(min(areas), 3) if areas else None
        hist_max = round(max(areas), 3) if areas else None
        latest_obs = obs_dicts[-1] if obs_dicts else None

        # Accumulate basin-level monthly series
        b_rain = basin_monthly_rain.setdefault(wb.basin, {})
        b_area = basin_monthly_area.setdefault(wb.basin, {})
        for r in rain_rows:
            ym = r.observation_date.strftime("%Y-%m")
            slot = b_rain.setdefault(ym, {"sum": 0.0, "norm": 0.0, "count": 0.0})
            slot["sum"] += float(r.rainfall_mm)
            slot["norm"] += float(r.seasonal_normal_mm)
            slot["count"] += 1.0
        for o in obs_rows:
            ym = o.observation_date.strftime("%Y-%m")
            b_area[ym] = round(b_area.get(ym, 0.0) + float(o.water_area_km2), 3)

        connected_rivers = [
            {"id": seg["id"], "name": seg["name"], "segment_type": seg["segment_type"]}
            for seg in RIVER_SEGMENTS
            if wb.id in seg["connected_water_body_ids"]
        ]
        wb_alerts = [a for a in all_alerts if a.water_body_id == wb.id and a.status != "resolved"]
        wb_insp = [i for i in all_inspections if i.water_body_id == wb.id]

        # Honest environmental indicators distinguishing observed vs indicator
        rain_anom_pct = rain_ctx.get("rainfall_anomaly_pct", 0.0) if rain_ctx.get("status") == "ok" else None
        indicators = {
            "water_spread_decline": bool(change_res.get("delta_pct", 0) < -10.0),
            "unusual_seasonal_change": bool(latest_anom.is_anomaly) if latest_anom else False,
            "potential_drought_watch": bool(rain_anom_pct is not None and rain_anom_pct < -25.0),
            "potential_flood_watch": bool(rain_anom_pct is not None and rain_anom_pct > 25.0),
            "indicator_basis": "model_indicator_from_demonstration_series",
        }

        basins_map.setdefault(wb.basin, []).append({
            "id": wb.id,
            "name": wb.name,
            "district": wb.district,
            "basin": wb.basin,
            "category": wb.category,
            "latitude": wb.latitude,
            "longitude": wb.longitude,
            "reference_area_km2": wb.reference_area_km2,
            "catchment_area_km2": wb.catchment_area_km2,
            "boundary_geojson": boundary.geojson if boundary else None,
            "catchment_geojson": wb.catchment_geojson,
            "historical_min_km2": hist_min,
            "historical_max_km2": hist_max,
            "latest_area_km2": latest_obs["water_area_km2"] if latest_obs else None,
            "latest_fill_pct": latest_obs["fill_ratio_pct"] if latest_obs else None,
            "latest_observation_date": latest_obs["observation_date"] if latest_obs else None,
            "seasonal_deviation_pct": change_res.get("seasonal_deviation_pct"),
            "delta_pct": change_res.get("delta_pct"),
            "change_type": change_res.get("change_type"),
            "rainfall_3m_mm": rain_ctx.get("cumulative_rainfall_mm"),
            "rainfall_3m_normal_mm": rain_ctx.get("seasonal_normal_mm"),
            "rainfall_anomaly_pct": rain_anom_pct,
            "rainfall_spread_correlation": rain_ctx.get("rainfall_spread_correlation"),
            "health_score": health.composite_score if health else None,
            "health_rating": health.rating if health else None,
            "anomaly_severity": latest_anom.severity if latest_anom else "low",
            "is_anomalous": bool(latest_anom.is_anomaly) if latest_anom else False,
            "open_alerts_count": len(wb_alerts),
            "inspection_count": len(wb_insp),
            "connected_channels": connected_rivers,
            "environmental_indicators": indicators,
            "history": [
                {
                    "month": o["observation_date"][:7],
                    "area_km2": o["water_area_km2"],
                    "fill_pct": o["fill_ratio_pct"],
                    "rainfall_mm": next(
                        (r["rainfall_mm"] for r in rain_dicts if r["observation_date"][:7] == o["observation_date"][:7]),
                        None,
                    ),
                    "normal_rain_mm": next(
                        (r["seasonal_normal_mm"] for r in rain_dicts if r["observation_date"][:7] == o["observation_date"][:7]),
                        None,
                    ),
                }
                for o in obs_dicts
            ],
            "alerts": [
                {
                    "id": a.id,
                    "priority": a.priority,
                    "reason": a.reason,
                    "recommended_action": a.recommended_action,
                    "observation_date": _iso(a.observation_date),
                    "status": a.status,
                }
                for a in wb_alerts
            ],
            "inspections": [
                {
                    "id": i.id,
                    "assigned_to": i.assigned_to,
                    "priority": i.priority,
                    "status": i.status,
                    "objective": i.objective,
                }
                for i in wb_insp
            ],
            "data_source_type": wb.data_source_type,
        })

    watersheds = []
    for name, items in basins_map.items():
        meta = BASIN_META.get(name, {
            "watershed_id": f"WS-{name[:6].upper()}",
            "region": "Tamil Nadu",
            "district_scope": "",
            "data_source_type": "demonstration",
            "notes": "",
        })
        b_rivers = [s for s in RIVER_SEGMENTS if s["basin"] == name]
        b_stations = [st for st in MONITORING_STATIONS if st["basin"] == name]
        b_alerts = sum(i["open_alerts_count"] for i in items)
        avg_health = round(sum((i["health_score"] or 0) for i in items) / max(len(items), 1), 1)
        status = "Attention Required" if b_alerts > 0 and avg_health < 68 else ("Watch" if b_alerts > 0 else "Normal")

        # Build bounding hull for simplified watershed boundary envelope
        lats = [i["latitude"] for i in items]
        lons = [i["longitude"] for i in items]
        pad = 0.045
        watershed_bounds = {
            "type": "Polygon",
            "coordinates": [[
                [round(min(lons) - pad, 5), round(min(lats) - pad, 5)],
                [round(max(lons) + pad, 5), round(min(lats) - pad, 5)],
                [round(max(lons) + pad, 5), round(max(lats) + pad, 5)],
                [round(min(lons) - pad, 5), round(max(lats) + pad, 5)],
                [round(min(lons) - pad, 5), round(min(lats) - pad, 5)],
            ]],
        }

        b_rain_series = basin_monthly_rain.get(name, {})
        b_area_series = basin_monthly_area.get(name, {})
        monthly_series = [
            {
                "month": ym,
                "area_km2": b_area_series.get(ym, 0.0),
                "rainfall_mm": round(vals["sum"] / max(vals["count"], 1.0), 1),
                "normal_rain_mm": round(vals["norm"] / max(vals["count"], 1.0), 1),
            }
            for ym, vals in sorted(b_rain_series.items())
        ]

        watersheds.append({
            "watershed_id": meta["watershed_id"],
            "name": name,
            "region": meta["region"],
            "district_scope": meta["district_scope"],
            "notes": meta["notes"],
            "monitoring_status": status,
            "data_source_type": meta["data_source_type"],
            "water_body_count": len(items),
            "river_segment_count": len(b_rivers),
            "monitoring_station_count": len(b_stations),
            "open_alerts_count": b_alerts,
            "avg_health_score": avg_health,
            "total_catchment_km2": round(sum(i["catchment_area_km2"] or 0 for i in items), 2),
            "total_reference_water_km2": round(sum(i["reference_area_km2"] for i in items), 2),
            "actual_runoff_estimate": "Data unavailable",
            "watershed_boundary_geojson": watershed_bounds,
            "monthly_series": monthly_series,
            "water_bodies": items,
            "rivers": b_rivers,
            "monitoring_stations": b_stations,
        })

    return {
        "summary": {
            "watershed_count": len(watersheds),
            "lake_count": len(bodies),
            "river_segment_count": len(RIVER_SEGMENTS),
            "monitoring_station_count": len(MONITORING_STATIONS),
            "total_catchment_km2": round(sum(w["total_catchment_km2"] for w in watersheds), 2),
            "open_alert_count": len(alert_pins),
        },
        "watersheds": watersheds,
        "rivers": RIVER_SEGMENTS,
        "monitoring_stations": MONITORING_STATIONS,
        "alert_locations": alert_pins,
        "community_locations": community_pins,
        "data_integrity": {
            "data_mode": "demonstration",
            "runoff_note": "Actual runoff volume is NOT calculated because high-resolution DEM, soil infiltration, and calibrated stream-gauge datasets are unavailable.",
            "river_note": "River and channel polylines are simplified conceptual alignments (`demonstration_schematic`). Real-time river flow rates and water-level gauge readings are marked 'Data unavailable' where no verified gauge feed exists.",
        },
    }


@router.get("/watershed/connectivity/{water_body_id}")
def get_lake_connectivity(water_body_id: str, db: Session = Depends(get_db)):
    wb = db.query(models.WaterBody).filter(models.WaterBody.id == water_body_id).first()
    if not wb:
        raise HTTPException(status_code=404, detail=f"Water body '{water_body_id}' not found.")
    wb_map = {w.id: w.name for w in db.query(models.WaterBody).all()}
    return compute_lake_connectivity(water_body_id, wb_map)


@router.get("/watershed/compare-lakes")
def compare_historical_lakes(
    ids: str = Query(..., description="Comma-separated 2 to 4 water-body IDs"),
    db: Session = Depends(get_db),
):
    id_list = [x.strip() for x in ids.split(",") if x.strip()]
    # Preserve order while deduplicating
    unique_ids = list(dict.fromkeys(id_list))
    if len(unique_ids) < 2 or len(unique_ids) > 4:
        raise HTTPException(status_code=400, detail="Please select between 2 and 4 unique water bodies to compare.")

    lakes_meta = []
    obs_by_wb: Dict[str, Dict[str, Dict[str, Any]]] = {}
    rain_by_wb: Dict[str, Dict[str, float]] = {}
    all_month_sets: List[set] = []

    for wid in unique_ids:
        wb = db.query(models.WaterBody).filter(models.WaterBody.id == wid).first()
        if not wb:
            raise HTTPException(status_code=404, detail=f"Water body '{wid}' not found.")
        obs_rows = (
            db.query(models.WaterSpreadObservation)
            .filter(models.WaterSpreadObservation.water_body_id == wid)
            .order_by(models.WaterSpreadObservation.observation_date.asc())
            .all()
        )
        rain_rows = (
            db.query(models.RainfallObservation)
            .filter(models.RainfallObservation.water_body_id == wid)
            .order_by(models.RainfallObservation.observation_date.asc())
            .all()
        )
        o_map: Dict[str, Dict[str, Any]] = {}
        for o in obs_rows:
            ym = o.observation_date.strftime("%Y-%m")
            o_map[ym] = {
                "area_km2": o.water_area_km2,
                "fill_pct": o.fill_ratio_pct,
                "date": _iso(o.observation_date),
            }
        obs_by_wb[wid] = o_map
        all_month_sets.append(set(o_map.keys()))

        r_map = {r.observation_date.strftime("%Y-%m"): float(r.rainfall_mm) for r in rain_rows}
        rain_by_wb[wid] = r_map

        areas = [v["area_km2"] for v in o_map.values()]
        max_a = max(areas) if areas else None
        min_a = min(areas) if areas else None
        latest_ym = max(o_map.keys()) if o_map else None
        latest_entry = o_map[latest_ym] if latest_ym else None
        obs_dicts = [_obs_to_dict(o) for o in obs_rows]
        cd = analyze_temporal_changes(obs_dicts) if len(obs_dicts) >= 2 else {}
        recent_rain = [r.rainfall_mm for r in rain_rows[-3:]] if rain_rows else []
        recent_norm = [r.seasonal_normal_mm for r in rain_rows[-3:]] if rain_rows else []

        lakes_meta.append({
            "id": wb.id,
            "name": wb.name,
            "district": wb.district,
            "category": wb.category,
            "reference_area_km2": wb.reference_area_km2,
            "min_area_km2": round(min_a, 3) if min_a is not None else None,
            "max_area_km2": round(max_a, 3) if max_a is not None else None,
            "latest_area_km2": round(latest_entry["area_km2"], 3) if latest_entry else None,
            "latest_observation_date": latest_entry["date"] if latest_entry else None,
            "seasonal_variation_pct": cd.get("seasonal_deviation_pct"),
            "delta_pct": cd.get("delta_pct"),
            "recent_3m_rainfall_mm": round(sum(recent_rain), 1) if recent_rain else None,
            "recent_3m_normal_mm": round(sum(recent_norm), 1) if recent_norm else None,
            "observation_count": len(o_map),
            "data_source_type": wb.data_source_type,
        })

    common_months = sorted(set.intersection(*all_month_sets)) if all_month_sets and all(all_month_sets) else []
    series = []
    for ym in common_months:
        row: Dict[str, Any] = {"month": ym}
        rain_vals = []
        for meta in lakes_meta:
            wid = meta["id"]
            entry = obs_by_wb[wid].get(ym)
            if entry:
                row[f"{wid}_area"] = round(entry["area_km2"], 3)
                peak = meta["max_area_km2"] or 1.0
                row[f"{wid}_norm"] = round((entry["area_km2"] / peak) * 100.0, 1) if peak > 0 else None
            else:
                row[f"{wid}_area"] = None
                row[f"{wid}_norm"] = None
            if ym in rain_by_wb[wid]:
                rain_vals.append(rain_by_wb[wid][ym])
        row["avg_rainfall_mm"] = round(sum(rain_vals) / len(rain_vals), 1) if rain_vals else None
        series.append(row)

    return {
        "lakes": lakes_meta,
        "common_month_count": len(common_months),
        "common_period": f"{common_months[0]} to {common_months[-1]}" if common_months else "Data unavailable",
        "series": series,
        "data_integrity": "Only common available observation months are plotted. Missing values are returned as null rather than interpolated.",
    }


@router.post("/watershed/investigate", status_code=201)
def run_watershed_risk_investigator(
    payload: WatershedInvestigateRequest,
    user: models.User = Depends(require_roles("authority", "analyst")),
    db: Session = Depends(get_db),
):
    """RBAC-protected AI Watershed Risk Investigator for a watershed, lake, or river segment."""
    t_type = payload.target_type
    t_id = payload.target_id.strip()

    if t_type == "lake":
        wb = db.query(models.WaterBody).filter(models.WaterBody.id == t_id).first()
        if not wb:
            raise HTTPException(status_code=404, detail=f"Water body '{t_id}' not found.")
        report = run_investigation_agent(db, wb.id, generated_by=user.email)
        return _serialize_investigation(report)

    findings: List[Dict[str, Any]] = []
    evidence_items: List[Dict[str, Any]] = []
    tool_trace: List[Dict[str, Any]] = []
    now_iso = datetime.now(timezone.utc).isoformat()

    if t_type == "river":
        seg = next((s for s in RIVER_SEGMENTS if s["id"] == t_id), None)
        if not seg:
            raise HTTPException(status_code=404, detail=f"River segment '{t_id}' not found.")

        tool_trace.append({
            "tool": "get_river_segment_profile",
            "arguments": {"river_id": seg["id"]},
            "timestamp": now_iso,
            "status": "success",
            "result_summary": f"Loaded schematic segment {seg['name']} linked to {len(seg['connected_water_body_ids'])} water body(ies).",
        })

        linked_wbs = (
            db.query(models.WaterBody)
            .filter(models.WaterBody.id.in_(seg["connected_water_body_ids"]))
            .all()
        )
        anchor_wb_id = linked_wbs[0].id if linked_wbs else db.query(models.WaterBody).first().id
        has_high = False
        for wb in linked_wbs:
            obs_rows = (
                db.query(models.WaterSpreadObservation)
                .filter(models.WaterSpreadObservation.water_body_id == wb.id)
                .order_by(models.WaterSpreadObservation.observation_date.asc())
                .all()
            )
            latest_anom = (
                db.query(models.AnomalyResult)
                .filter(models.AnomalyResult.water_body_id == wb.id)
                .order_by(desc(models.AnomalyResult.observation_date))
                .first()
            )
            latest_obs = obs_rows[-1] if obs_rows else None
            obs_date = _iso(latest_obs.observation_date)[:10] if latest_obs else "Data unavailable"
            is_hi = bool(latest_anom and latest_anom.severity == "high")
            if is_hi:
                has_high = True
            f_text = f"Connected water body {wb.name} shows {'elevated seasonal anomaly' if is_hi else 'no high-severity anomaly'}."
            s_text = (
                f"Latest spread {latest_obs.water_area_km2:.2f} km² ({latest_obs.fill_ratio_pct:.1f}% fill); anomaly z-score={latest_anom.seasonal_z_score:+.2f}."
                if latest_obs and latest_anom
                else "Insufficient stored observations."
            )
            findings.append({
                "finding": f_text,
                "supporting_observation": s_text,
                "observation_date": obs_date,
                "data_source": wb.data_source_type,
                "confidence_uncertainty": "Moderate — optical surface extent only; hydraulic connectivity is schematic.",
                "recommended_verification_action": "Verify water-level and inlet/outlet channel condition during field inspection." if is_hi else "Maintain routine satellite monitoring.",
            })
            evidence_items.append({
                "source_type": "satellite",
                "source_ref": f"OBS-{wb.id}-LATEST",
                "summary": f"{f_text} {s_text}",
                "value_json": {"observation_date": obs_date, "is_high": is_hi},
            })

        findings.append({
            "finding": "Direct river flow and gauge water-level telemetry is missing.",
            "supporting_observation": "observed_flow_m3s = null; observed_water_level_m = null",
            "observation_date": "Data unavailable",
            "data_source": "demonstration_schematic",
            "confidence_uncertainty": "High uncertainty regarding actual discharge or flood volume.",
            "recommended_verification_action": "Integrate calibrated stream-gauge telemetry before asserting discharge risk.",
        })
        evidence_items.append({
            "source_type": "river_gauge",
            "source_ref": seg["id"],
            "summary": "Live flow/water-level readings are unavailable; schematic segment only.",
            "value_json": {"observed_flow_m3s": None, "observed_water_level_m": None},
        })

        priority = "high" if has_high else "medium"
        title = f"Watershed Risk Investigation — {seg['name']}"
        obs_summary = f"Evaluated schematic river/channel segment {seg['id']} connected to {', '.join(w.name for w in linked_wbs)}."
        assessment = f"Connected water-body anomalies detected={has_high}. Direct river discharge measurements are unavailable, so flood/drought risk cannot be confirmed from channel telemetry alone."
        action = "Consider targeted field verification of linked lake inlets/outlets and establish gauge monitoring." if has_high else "Continue monitoring connected lakes via Sentinel-2 revisit cycles."
        anchor_id = anchor_wb_id

    else:  # watershed
        matched_basin = next(
            (name for name, meta in BASIN_META.items() if meta["watershed_id"] == t_id or name == t_id),
            None,
        )
        if not matched_basin:
            raise HTTPException(status_code=404, detail=f"Watershed '{t_id}' not found.")
        wbs = db.query(models.WaterBody).filter(models.WaterBody.basin == matched_basin).all()
        if not wbs:
            raise HTTPException(status_code=404, detail=f"No water bodies found in watershed '{matched_basin}'.")
        anchor_id = wbs[0].id
        tool_trace.append({
            "tool": "get_watershed_water_bodies",
            "arguments": {"watershed": matched_basin},
            "timestamp": now_iso,
            "status": "success",
            "result_summary": f"Retrieved {len(wbs)} monitored water body(ies) in {matched_basin}.",
        })

        high_count = 0
        for wb in wbs:
            obs_rows = (
                db.query(models.WaterSpreadObservation)
                .filter(models.WaterSpreadObservation.water_body_id == wb.id)
                .order_by(models.WaterSpreadObservation.observation_date.asc())
                .all()
            )
            rain_rows = (
                db.query(models.RainfallObservation)
                .filter(models.RainfallObservation.water_body_id == wb.id)
                .order_by(models.RainfallObservation.observation_date.asc())
                .all()
            )
            latest_anom = (
                db.query(models.AnomalyResult)
                .filter(models.AnomalyResult.water_body_id == wb.id)
                .order_by(desc(models.AnomalyResult.observation_date))
                .first()
            )
            obs_dicts = [_obs_to_dict(o) for o in obs_rows]
            rain_dicts = [_rain_to_dict(r) for r in rain_rows]
            cd = analyze_temporal_changes(obs_dicts)
            r_ctx = analyze_rainfall_context(rain_dicts, obs_dicts)
            is_hi = bool(latest_anom and latest_anom.severity == "high") or cd.get("change_type") == "unusual_reduction"
            if is_hi:
                high_count += 1
            obs_date = obs_dicts[-1]["observation_date"][:10] if obs_dicts else "Data unavailable"
            findings.append({
                "finding": f"{wb.name}: {cd.get('change_type', 'unknown').replace('_', ' ')}",
                "supporting_observation": f"Area {cd.get('comparison_area_km2', 'n/a')} km² (seasonal dev {cd.get('seasonal_deviation_pct', 0):+.1f}%); 3M rain anomaly {r_ctx.get('rainfall_anomaly_pct', 0):+.1f}%.",
                "observation_date": obs_date,
                "data_source": wb.data_source_type,
                "confidence_uncertainty": "Moderate — derived from demonstration optical/rainfall series; causal drivers unverified.",
                "recommended_verification_action": "Prioritize field inspection and bund/inlet check." if is_hi else "Maintain standard satellite cadence.",
            })
            evidence_items.append({
                "source_type": "satellite",
                "source_ref": f"WS-{wb.id}",
                "summary": f"{wb.name}: {cd.get('change_type', 'n/a')} ({cd.get('seasonal_deviation_pct', 0):+.1f}% vs seasonal median), 3M rain {r_ctx.get('rainfall_anomaly_pct', 0):+.1f}%.",
                "value_json": {"observation_date": obs_date, "rainfall_anomaly_pct": r_ctx.get("rainfall_anomaly_pct")},
            })

        priority = "high" if high_count > 0 else "low"
        title = f"AI Watershed Risk Investigation — {matched_basin}"
        obs_summary = f"Aggregated {len(wbs)} monitored water body(ies) across {matched_basin}; {high_count} site(s) show elevated seasonal anomaly indicators."
        assessment = (
            f"Basin screening flagged {high_count} of {len(wbs)} monitored sites for elevated variation. "
            "Observed water-spread anomalies are distinct from confirmed environmental harm; causal factors require ground verification."
        )
        action = (
            "Schedule priority field verification for flagged lakes and review community reports for corroboration."
            if high_count > 0
            else "Maintain routine satellite monitoring across the basin."
        )

    uncertainty = (
        "Demonstration dataset provenance applies. Actual watershed runoff and live river discharge are unavailable. "
        "No causal claims are asserted without independent ground verification."
    )

    report = models.InvestigationReport(
        water_body_id=anchor_id,
        title=title,
        observation_summary=obs_summary,
        ai_assessment=assessment,
        recommended_action=action,
        uncertainty_statement=uncertainty,
        priority_level=priority,
        tool_trace=tool_trace,
        structured_payload={
            "target_type": t_type,
            "target_id": t_id,
            "findings": findings,
        },
        agent_version="eriwatch_watershed_investigator_v1.0",
        generated_by=user.email,
    )
    db.add(report)
    db.flush()
    for ev in evidence_items:
        db.add(
            models.EvidenceRecord(
                investigation_id=report.id,
                source_type=ev["source_type"],
                source_ref=ev["source_ref"],
                summary=ev["summary"],
                value_json=ev["value_json"],
            )
        )
    db.add(
        models.AuditLog(
            actor=user.email,
            actor_role=user.role,
            action="RUN_WATERSHED_INVESTIGATOR",
            entity_type="investigation_report",
            entity_id=str(report.id),
            details={"target_type": t_type, "target_id": t_id, "priority": priority},
        )
    )
    db.commit()
    db.refresh(report)
    return _serialize_investigation(report)


# ---------- Authority Portal ----------

@router.get("/authority/overview")
def get_authority_overview(
    user: models.User = Depends(require_roles("authority", "analyst")),
    db: Session = Depends(get_db),
):
    models_reg = db.query(models.ModelVersion).all()
    logs = db.query(models.AuditLog).order_by(desc(models.AuditLog.created_at)).limit(40).all()
    return {
        "current_user": {"email": user.email, "full_name": user.full_name, "role": user.role},
        "model_versions": [
            {
                "model_key": m.model_key,
                "display_name": m.display_name,
                "version": m.version,
                "algorithm": m.algorithm,
                "status": m.status,
                "notes": m.notes,
            }
            for m in models_reg
        ],
        "audit_logs": [
            {
                "id": l.id,
                "actor": l.actor,
                "actor_role": l.actor_role,
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "details": l.details,
                "created_at": _iso(l.created_at),
            }
            for l in logs
        ],
    }


@router.patch("/authority/water-bodies/{water_body_id}/status")
def update_water_body_status(
    water_body_id: str,
    payload: WaterBodyStatusUpdate,
    user: models.User = Depends(require_roles("authority")),
    db: Session = Depends(get_db),
):
    wb = db.query(models.WaterBody).filter(models.WaterBody.id == water_body_id).first()
    if not wb:
        raise HTTPException(status_code=404, detail="Water body not found.")
    wb.monitoring_status = payload.monitoring_status
    db.add(
        models.AuditLog(
            actor=user.email,
            actor_role=user.role,
            action="UPDATE_WATER_BODY_STATUS",
            entity_type="water_body",
            entity_id=wb.id,
            details={"monitoring_status": payload.monitoring_status},
        )
    )
    db.commit()
    return {"id": wb.id, "monitoring_status": wb.monitoring_status}
