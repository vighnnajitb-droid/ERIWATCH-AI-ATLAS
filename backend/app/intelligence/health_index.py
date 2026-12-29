"""Configurable, explainable Water-Body Health Index (0–100).

NOTE: This composite index is an analytical decision-support indicator created by ERIWATCH AI.
It is NOT an officially recognized regulatory or environmental standard.
"""

from typing import Any, Dict, List, Optional

import numpy as np

MODEL_VERSION = "health_index_v1.0"

DEFAULT_WEIGHTS: Dict[str, float] = {
    "water_spread_level": 0.25,
    "seasonal_stability": 0.25,
    "rainfall_adjusted": 0.15,
    "indicator_availability": 0.10,
    "observation_reliability": 0.15,
    "community_signal": 0.10,
}


def compute_health_index(
    observations: List[Dict[str, Any]],
    rainfall_context: Dict[str, Any],
    reference_area_km2: float,
    verified_community_issues: int = 0,
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Calculate composite condition score (0-100) with full component breakdown."""
    w_raw = weights if weights else DEFAULT_WEIGHTS
    total_w = sum(max(float(v), 0.0) for v in w_raw.values()) or 1.0
    w = {k: max(float(v), 0.0) / total_w for k, v in w_raw.items()}

    if not observations:
        return {
            "model_version": MODEL_VERSION,
            "composite_score": 0.0,
            "rating": "Insufficient Data",
            "component_scores": {},
            "weights_used": w,
            "methodology_note": "No satellite observations available to compute indicator.",
        }

    ordered = sorted(observations, key=lambda x: x["observation_date"])
    latest = ordered[-1]
    latest_area = float(latest["water_area_km2"])
    fill_pct = (latest_area / reference_area_km2 * 100.0) if reference_area_km2 > 0 else 50.0

    # 1. Water-spread level (0-100)
    spread_score = float(np.clip(fill_pct * 1.15, 10.0, 100.0))

    # 2. Seasonal stability (deviation from same-month median)
    month = latest["observation_date"][5:7]
    same_m = [float(o["water_area_km2"]) for o in ordered if o["observation_date"][5:7] == month]
    med = float(np.median(same_m)) if same_m else latest_area
    dev_pct = ((latest_area - med) / med * 100.0) if med > 0 else 0.0
    seasonal_score = float(np.clip(90.0 - max(0.0, -dev_pct) * 2.2 - max(0.0, dev_pct - 25.0) * 0.6, 5.0, 100.0))

    # 3. Rainfall-adjusted variation
    rain_anom = float(rainfall_context.get("rainfall_anomaly_pct", 0.0)) if rainfall_context.get("status") == "ok" else 0.0
    # Penalize water spread dropping faster than rainfall deficit warrants
    unexplained_drop = max(0.0, -dev_pct - max(0.0, -rain_anom * 0.7))
    rain_adj_score = float(np.clip(92.0 - unexplained_drop * 2.1, 10.0, 100.0))

    # 4. Indicator availability (completeness of last 12 months)
    avail_score = float(np.clip((min(len(ordered), 12) / 12.0) * 100.0, 20.0, 100.0))

    # 5. Observation reliability (cloud cover penalty)
    cloud = float(latest.get("cloud_cover_pct", 0.0))
    rel_score = float(np.clip(100.0 - cloud * 1.1, 15.0, 100.0))

    # 6. Verified community observations
    comm_score = float(np.clip(95.0 - verified_community_issues * 18.0, 20.0, 100.0))

    components = {
        "water_spread_level": round(spread_score, 1),
        "seasonal_stability": round(seasonal_score, 1),
        "rainfall_adjusted": round(rain_adj_score, 1),
        "indicator_availability": round(avail_score, 1),
        "observation_reliability": round(rel_score, 1),
        "community_signal": round(comm_score, 1),
    }

    composite = sum(components[k] * w.get(k, 0.0) for k in components)
    composite = round(float(np.clip(composite, 0.0, 100.0)), 1)

    if composite >= 78:
        rating = "Good"
    elif composite >= 60:
        rating = "Fair"
    elif composite >= 42:
        rating = "Watch"
    else:
        rating = "Critical"

    return {
        "model_version": MODEL_VERSION,
        "composite_score": composite,
        "rating": rating,
        "component_scores": components,
        "weights_used": {k: round(v, 3) for k, v in w.items()},
        "methodology_note": (
            "Weighted composite of six transparent sub-indicators (0–100). "
            "Internal ERIWATCH AI decision-support indicator — NOT an officially recognized environmental standard."
        ),
    }
