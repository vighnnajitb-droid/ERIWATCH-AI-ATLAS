"""Rainfall context analysis and spread-divergence screening."""

from typing import Any, Dict, List

import numpy as np

MODEL_VERSION = "rainfall_analyzer_v1.0"


def analyze_rainfall_context(
    rainfall_records: List[Dict[str, Any]],
    water_observations: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Summarize recent 3-month cumulative rainfall versus seasonal normal and correlation with water spread."""
    if not rainfall_records:
        return {
            "model_version": MODEL_VERSION,
            "status": "no_rainfall_data",
            "message": "No rainfall records available for this water body.",
        }

    r_sorted = sorted(rainfall_records, key=lambda x: x["observation_date"])
    recent = r_sorted[-min(3, len(r_sorted)):]
    cum_rain = float(sum(float(r["rainfall_mm"]) for r in recent))
    cum_normal = float(sum(float(r.get("seasonal_normal_mm", 0.0)) for r in recent))
    rain_anomaly_pct = ((cum_rain - cum_normal) / cum_normal * 100.0) if cum_normal > 0 else 0.0

    # Compute correlation between lagged rainfall and water-spread area
    r_map = {r["observation_date"][:7]: float(r["rainfall_mm"]) for r in r_sorted}
    paired_r, paired_w = [], []
    w_sorted = sorted(water_observations, key=lambda x: x["observation_date"])
    for obs in w_sorted:
        ym = obs["observation_date"][:7]
        if ym in r_map:
            paired_r.append(r_map[ym])
            paired_w.append(float(obs["water_area_km2"]))

    corr = None
    if len(paired_r) >= 4 and np.std(paired_r) > 1e-6 and np.std(paired_w) > 1e-6:
        corr = round(float(np.corrcoef(paired_r, paired_w)[0, 1]), 3)

    if rain_anomaly_pct < -25:
        condition = "rainfall_deficit"
    elif rain_anomaly_pct > 25:
        condition = "above_normal_rainfall"
    else:
        condition = "near_normal_rainfall"

    return {
        "model_version": MODEL_VERSION,
        "status": "ok",
        "window_months": len(recent),
        "cumulative_rainfall_mm": round(cum_rain, 1),
        "seasonal_normal_mm": round(cum_normal, 1),
        "rainfall_anomaly_pct": round(rain_anomaly_pct, 1),
        "condition": condition,
        "rainfall_spread_correlation": corr,
        "latest_month_rainfall_mm": round(float(r_sorted[-1]["rainfall_mm"]), 1),
        "latest_month_normal_mm": round(float(r_sorted[-1].get("seasonal_normal_mm", 0.0)), 1),
    }
