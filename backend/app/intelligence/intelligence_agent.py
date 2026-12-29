"""Tool-based Explainable AI Water Intelligence Agent.

Retrieves verified platform records through explicit, auditable tool functions:
  - get_water_body_profile
  - get_recent_observations
  - get_rainfall_context
  - get_latest_anomaly_analysis
  - get_forecast_summary
  - get_community_reports
  - get_health_index

Synthesizes an evidence-backed investigation summary with explicit uncertainty statements,
never fabricating measurements or making unsupported legal/safety declarations.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.db import models
from app.intelligence.change_detection import analyze_temporal_changes
from app.intelligence.encroachment_analyzer import screen_boundary_changes
from app.intelligence.explainability_engine import format_evidence_item
from app.intelligence.health_index import compute_health_index
from app.intelligence.rainfall_analyzer import analyze_rainfall_context
from app.intelligence.water_forecaster import generate_water_forecast

AGENT_VERSION = "eriwatch_agent_v1.0"


def _iso(dt: datetime) -> str:
    return dt.isoformat() if dt else ""


def run_investigation_agent(
    db: Session,
    water_body_id: str,
    generated_by: str = "eriwatch_analyst",
) -> models.InvestigationReport:
    """Execute tool-based retrieval and persist a structured InvestigationReport with EvidenceRecords."""
    wb = db.query(models.WaterBody).filter(models.WaterBody.id == water_body_id).first()
    if not wb:
        raise ValueError(f"Water body '{water_body_id}' not found.")

    tool_trace: List[Dict[str, Any]] = []
    evidence_items: List[Dict[str, Any]] = []

    # Tool 1: Digital Twin profile
    tool_trace.append({
        "tool": "get_water_body_profile",
        "arguments": {"water_body_id": wb.id},
        "timestamp": _iso(datetime.now(timezone.utc)),
        "status": "success",
        "result_summary": f"Loaded {wb.name} ({wb.category}, {wb.district}, ref area {wb.reference_area_km2:.2f} km²).",
    })

    # Tool 2: Satellite-derived water-spread observations
    obs_rows = (
        db.query(models.WaterSpreadObservation)
        .filter(models.WaterSpreadObservation.water_body_id == wb.id)
        .order_by(models.WaterSpreadObservation.observation_date.asc())
        .all()
    )
    obs_dicts = [
        {
            "observation_date": _iso(o.observation_date),
            "water_area_km2": o.water_area_km2,
            "fill_ratio_pct": o.fill_ratio_pct,
            "ndwi_mean": o.ndwi_mean,
            "mndwi_mean": o.mndwi_mean,
            "cloud_cover_pct": o.cloud_cover_pct,
            "vegetation_proxy": o.vegetation_proxy,
            "turbidity_proxy": o.turbidity_proxy,
            "algal_proxy": o.algal_proxy,
            "data_source_type": o.data_source_type,
        }
        for o in obs_rows
    ]
    tool_trace.append({
        "tool": "get_recent_observations",
        "arguments": {"water_body_id": wb.id},
        "timestamp": _iso(datetime.now(timezone.utc)),
        "status": "success",
        "result_summary": f"Retrieved {len(obs_dicts)} water-spread observations ({obs_dicts[0]['observation_date'][:10] if obs_dicts else 'n/a'} to {obs_dicts[-1]['observation_date'][:10] if obs_dicts else 'n/a'}).",
    })

    # Tool 3: Multi-temporal change detection
    change_res = analyze_temporal_changes(obs_dicts)
    tool_trace.append({
        "tool": "run_change_detection",
        "arguments": {"water_body_id": wb.id},
        "timestamp": _iso(datetime.now(timezone.utc)),
        "status": "success",
        "result_summary": f"Change type: {change_res.get('change_type', 'n/a')} ({change_res.get('delta_pct', 0):+.1f}% vs baseline).",
    })
    if change_res.get("status") == "ok":
        evidence_items.append(
            format_evidence_item(
                "satellite",
                f"OBS-{wb.id}-LATEST",
                f"Latest water-spread area: {change_res['comparison_area_km2']:.2f} km² on {change_res['comparison_date'][:10]} "
                f"(seasonal median: {change_res['seasonal_median_km2']:.2f} km², deviation: {change_res['seasonal_deviation_pct']:+.1f}%).",
                change_res,
            )
        )

    # Tool 4: Rainfall context
    rain_rows = (
        db.query(models.RainfallObservation)
        .filter(models.RainfallObservation.water_body_id == wb.id)
        .order_by(models.RainfallObservation.observation_date.asc())
        .all()
    )
    rain_dicts = [
        {
            "observation_date": _iso(r.observation_date),
            "rainfall_mm": r.rainfall_mm,
            "seasonal_normal_mm": r.seasonal_normal_mm,
        }
        for r in rain_rows
    ]
    rain_ctx = analyze_rainfall_context(rain_dicts, obs_dicts)
    tool_trace.append({
        "tool": "get_rainfall_context",
        "arguments": {"water_body_id": wb.id},
        "timestamp": _iso(datetime.now(timezone.utc)),
        "status": "success",
        "result_summary": f"3-month rainfall: {rain_ctx.get('cumulative_rainfall_mm', 'n/a')} mm vs normal {rain_ctx.get('seasonal_normal_mm', 'n/a')} mm ({rain_ctx.get('rainfall_anomaly_pct', 0):+.1f}%).",
    })
    if rain_ctx.get("status") == "ok":
        evidence_items.append(
            format_evidence_item(
                "rainfall",
                f"RAIN-{wb.id}-3M",
                f"3-month cumulative rainfall {rain_ctx['cumulative_rainfall_mm']:.1f} mm vs normal "
                f"{rain_ctx['seasonal_normal_mm']:.1f} mm ({rain_ctx['rainfall_anomaly_pct']:+.1f}%, {rain_ctx['condition'].replace('_', ' ')}).",
                rain_ctx,
            )
        )

    # Tool 5: Stored anomaly detection results
    latest_anom = (
        db.query(models.AnomalyResult)
        .filter(models.AnomalyResult.water_body_id == wb.id)
        .order_by(models.AnomalyResult.observation_date.desc())
        .first()
    )
    tool_trace.append({
        "tool": "get_latest_anomaly_analysis",
        "arguments": {"water_body_id": wb.id},
        "timestamp": _iso(datetime.now(timezone.utc)),
        "status": "success",
        "result_summary": (
            f"Latest anomaly flag={latest_anom.is_anomaly}, severity={latest_anom.severity}, score={latest_anom.anomaly_score:.3f}."
            if latest_anom
            else "No stored anomaly results found."
        ),
    })
    if latest_anom:
        evidence_items.append(
            format_evidence_item(
                "anomaly",
                f"ANOM-{latest_anom.id}",
                f"Isolation Forest + seasonal baseline ({latest_anom.model_version}): severity={latest_anom.severity}, "
                f"z-score={latest_anom.seasonal_z_score:+.2f}. {latest_anom.reason}",
                {
                    "is_anomaly": latest_anom.is_anomaly,
                    "anomaly_score": latest_anom.anomaly_score,
                    "seasonal_z_score": latest_anom.seasonal_z_score,
                    "severity": latest_anom.severity,
                },
            )
        )

    # Tool 6: Forecast (experimental)
    forecast_res = generate_water_forecast(obs_dicts, rain_dicts, horizon_months=3, reference_area_km2=wb.reference_area_km2)
    tool_trace.append({
        "tool": "get_forecast_summary",
        "arguments": {"water_body_id": wb.id, "horizon_months": 3},
        "timestamp": _iso(datetime.now(timezone.utc)),
        "status": "success",
        "result_summary": f"Generated {len(forecast_res['forecasts'])} experimental forecast steps via {forecast_res['model_name']}.",
    })
    if forecast_res["forecasts"]:
        f1 = forecast_res["forecasts"][0]
        evidence_items.append(
            format_evidence_item(
                "forecast",
                f"FCST-{wb.id}-M1",
                f"Experimental 1-month projection ({forecast_res['model_name']}): "
                f"{f1['predicted_area_km2']:.2f} km² (range {f1['lower_bound_km2']:.2f}–{f1['upper_bound_km2']:.2f} km²).",
                f1,
            )
        )

    # Tool 7: Community reports & health index
    comm_rows = (
        db.query(models.CommunityReport)
        .filter(models.CommunityReport.water_body_id == wb.id)
        .order_by(models.CommunityReport.created_at.desc())
        .all()
    )
    verified_count = sum(1 for c in comm_rows if c.status == "verified")
    pending_count = sum(1 for c in comm_rows if c.status == "pending")
    tool_trace.append({
        "tool": "get_community_reports",
        "arguments": {"water_body_id": wb.id},
        "timestamp": _iso(datetime.now(timezone.utc)),
        "status": "success",
        "result_summary": f"Found {len(comm_rows)} community reports ({verified_count} verified, {pending_count} pending verification).",
    })
    if comm_rows:
        evidence_items.append(
            format_evidence_item(
                "community",
                f"COMM-{wb.id}",
                f"{len(comm_rows)} citizen report(s) on file ({verified_count} verified, {pending_count} unverified/pending). "
                "Unverified reports are treated as leads only, not confirmed facts.",
                {"total": len(comm_rows), "verified": verified_count, "pending": pending_count},
            )
        )

    health_res = compute_health_index(obs_dicts, rain_ctx, wb.reference_area_km2, verified_count)
    tool_trace.append({
        "tool": "get_health_index",
        "arguments": {"water_body_id": wb.id},
        "timestamp": _iso(datetime.now(timezone.utc)),
        "status": "success",
        "result_summary": f"Composite Water Health Index: {health_res['composite_score']}/100 ({health_res['rating']}).",
    })
    evidence_items.append(
        format_evidence_item(
            "health_index",
            f"HEALTH-{wb.id}",
            f"Composite condition indicator: {health_res['composite_score']}/100 ({health_res['rating']}). Not an official regulatory standard.",
            health_res,
        )
    )

    enc_res = screen_boundary_changes(obs_dicts, wb.reference_area_km2)

    # Synthesize grounded, non-speculative assessment
    dev_pct = float(change_res.get("seasonal_deviation_pct", 0.0))
    change_type = change_res.get("change_type", "stable")
    is_high = (latest_anom and latest_anom.severity == "high") or change_type == "unusual_reduction" or health_res["composite_score"] < 48
    is_med = (latest_anom and latest_anom.is_anomaly) or verified_count > 0 or health_res["composite_score"] < 68

    priority = "high" if is_high else ("medium" if is_med else "low")

    obs_summary = (
        f"Latest satellite-derived water-spread area for {wb.name} is "
        f"{change_res.get('comparison_area_km2', 0):.2f} km² ({obs_dicts[-1]['fill_ratio_pct']:.1f}% of reference area), "
        f"compared with its historical same-month median of {change_res.get('seasonal_median_km2', 0):.2f} km² "
        f"({dev_pct:+.1f}%)."
        if obs_dicts
        else f"No satellite observations are currently stored for {wb.name}."
    )

    if priority == "high":
        assessment = (
            f"An unusual variation has been detected for {wb.name} (Health Index: {health_res['composite_score']}/100, "
            f"rating: {health_res['rating']}). Recent rainfall is {rain_ctx.get('rainfall_anomaly_pct', 0):+.1f}% vs seasonal normal. "
            "Multiple indicators diverge from expected seasonal behavior; causal factors require ground verification."
        )
        action = (
            "Arrange a priority field inspection to verify current water extent, inlet/outlet flow conditions, "
            "bund integrity, and any boundary-zone land-cover shifts flagged during screening."
        )
    elif priority == "medium":
        assessment = (
            f"Moderate environmental variation observed for {wb.name} (Health Index: {health_res['composite_score']}/100, "
            f"rating: {health_res['rating']}). Continue close tracking across upcoming Sentinel-2 revisit cycles."
        )
        action = "Schedule a routine verification inspection and review pending community observations for corroboration."
    else:
        assessment = (
            f"{wb.name} is currently operating within its expected seasonal water-spread envelope "
            f"(Health Index: {health_res['composite_score']}/100, rating: {health_res['rating']})."
        )
        action = "Maintain standard satellite monitoring cadence; no urgent field escalation required at this time."

    uncertainty = (
        f"Data provenance: {wb.data_source_type}. Optical satellite imagery estimates horizontal water-spread extent ONLY "
        "and cannot measure water depth, volume, drinking-water safety, or legal encroachment. "
        f"Cloud-cover note: {change_res.get('reliability_note', 'n/a')} "
        "Forecast projections are experimental and assume climatological-normal rainfall."
    )

    report = models.InvestigationReport(
        water_body_id=wb.id,
        title=f"AI Evidence Investigation — {wb.name}",
        observation_summary=obs_summary,
        ai_assessment=assessment,
        recommended_action=action,
        uncertainty_statement=uncertainty,
        priority_level=priority,
        tool_trace=tool_trace,
        structured_payload={
            "water_body": {
                "id": wb.id,
                "name": wb.name,
                "district": wb.district,
                "category": wb.category,
                "data_source_type": wb.data_source_type,
            },
            "change_detection": change_res,
            "rainfall_context": rain_ctx,
            "health_index": health_res,
            "encroachment_screening": enc_res,
            "forecast_experimental": forecast_res,
        },
        agent_version=AGENT_VERSION,
        generated_by=generated_by,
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
            actor=generated_by,
            actor_role="analyst",
            action="GENERATE_INVESTIGATION_REPORT",
            entity_type="investigation_report",
            entity_id=str(report.id),
            details={"water_body_id": wb.id, "priority": priority},
        )
    )
    db.commit()
    db.refresh(report)
    return report
