"""Multi-temporal water-spread change detection and seasonal baseline comparison."""

from typing import Any, Dict, List, Optional

import numpy as np

MODEL_VERSION = "change_detection_v1.0"


def analyze_temporal_changes(
    observations: List[Dict[str, Any]],
    baseline_date: Optional[str] = None,
    comparison_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluate water-spread change between two observations and detect multi-period trends.

    Each observation dict must include: observation_date (ISO str), water_area_km2, cloud_cover_pct,
    and optionally reliability_score.
    """
    if len(observations) < 2:
        return {
            "model_version": MODEL_VERSION,
            "status": "insufficient_data",
            "message": "At least two observations are required for multi-temporal change detection.",
        }

    ordered = sorted(observations, key=lambda x: x["observation_date"])
    if baseline_date:
        matches = [o for o in ordered if o["observation_date"][:10] == baseline_date[:10]]
        base_obs = matches[0] if matches else ordered[0]
    else:
        # Default to same month previous year if available, else first observation
        last_month = ordered[-1]["observation_date"][5:7]
        same_month_prior = [o for o in ordered[:-1] if o["observation_date"][5:7] == last_month]
        base_obs = same_month_prior[-1] if same_month_prior else ordered[0]

    if comparison_date:
        matches = [o for o in ordered if o["observation_date"][:10] == comparison_date[:10]]
        comp_obs = matches[0] if matches else ordered[-1]
    else:
        comp_obs = ordered[-1]

    base_area = float(base_obs["water_area_km2"])
    comp_area = float(comp_obs["water_area_km2"])
    delta_km2 = comp_area - base_area
    delta_pct = (delta_km2 / base_area * 100.0) if base_area > 0 else 0.0

    # Linear trend over last 6 observations
    recent = ordered[-min(6, len(ordered)):]
    y = np.array([float(o["water_area_km2"]) for o in recent], dtype=np.float64)
    x = np.arange(len(y), dtype=np.float64)
    slope = float(np.polyfit(x, y, 1)[0]) if len(y) >= 2 else 0.0

    # Seasonal median for comparison month
    comp_month = comp_obs["observation_date"][5:7]
    seasonal_vals = [float(o["water_area_km2"]) for o in ordered if o["observation_date"][5:7] == comp_month]
    seasonal_median = float(np.median(seasonal_vals)) if seasonal_vals else float(np.median([o["water_area_km2"] for o in ordered]))
    seasonal_dev_pct = ((comp_area - seasonal_median) / seasonal_median * 100.0) if seasonal_median > 0 else 0.0

    # Reliability note accounting for cloud cover & seasonal mismatch
    max_cloud = max(float(base_obs.get("cloud_cover_pct", 0)), float(comp_obs.get("cloud_cover_pct", 0)))
    same_season = base_obs["observation_date"][5:7] == comp_obs["observation_date"][5:7]
    notes: List[str] = []
    if max_cloud > 25:
        notes.append(f"Elevated cloud cover ({max_cloud:.1f}%) reduces optical certainty.")
    if not same_season:
        notes.append("Baseline and comparison observations occur in different calendar months; seasonal effects may apply.")
    if not notes:
        notes.append("Observations are seasonally aligned with low cloud contamination.")

    if delta_pct <= -25.0 or (seasonal_dev_pct <= -20.0 and slope < -0.05):
        change_type = "unusual_reduction"
    elif delta_pct < -8.0:
        change_type = "reduction"
    elif delta_pct >= 15.0:
        change_type = "expansion"
    else:
        change_type = "stable"

    return {
        "model_version": MODEL_VERSION,
        "status": "ok",
        "baseline_date": base_obs["observation_date"],
        "comparison_date": comp_obs["observation_date"],
        "baseline_area_km2": round(base_area, 3),
        "comparison_area_km2": round(comp_area, 3),
        "delta_area_km2": round(delta_km2, 3),
        "delta_pct": round(delta_pct, 2),
        "seasonal_median_km2": round(seasonal_median, 3),
        "seasonal_deviation_pct": round(seasonal_dev_pct, 2),
        "recent_slope_km2_per_month": round(slope, 4),
        "persistent_decline": bool(slope < -0.08 and delta_pct < -10.0),
        "change_type": change_type,
        "seasonal_adjusted": same_season,
        "max_cloud_cover_pct": round(max_cloud, 1),
        "reliability_note": " ".join(notes),
    }
