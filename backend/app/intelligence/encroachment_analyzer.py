"""Encroachment & boundary land-cover change screening module.

IMPORTANT DISCLAIMER:
Satellite imagery screening can highlight potential land-cover shifts or reductions in
mapped water-body extent near historical boundaries. It CANNOT establish legal encroachment,
ownership, or unlawful occupation. Independent cadastral survey and field verification
are mandatory before taking any administrative or legal action.
"""

from typing import Any, Dict, List

import numpy as np

MODEL_VERSION = "encroachment_screener_v1.0"
LEGAL_DISCLAIMER = (
    "Satellite imagery identifies possible surface-extent or boundary-zone land-cover changes only. "
    "It does NOT establish legal encroachment or identify unlawful occupation. Independent field "
    "verification and official land-record surveys are required."
)


def screen_boundary_changes(
    observations: List[Dict[str, Any]],
    reference_area_km2: float,
) -> Dict[str, Any]:
    """Compare earliest and latest comparable peak/mean water extents to flag boundary screening priority."""
    if len(observations) < 6:
        return {
            "model_version": MODEL_VERSION,
            "status": "insufficient_data",
            "disclaimer": LEGAL_DISCLAIMER,
        }

    ordered = sorted(observations, key=lambda x: x["observation_date"])
    half = len(ordered) // 2
    early = ordered[:half]
    late = ordered[half:]

    early_peak = float(np.percentile([float(o["water_area_km2"]) for o in early], 90))
    late_peak = float(np.percentile([float(o["water_area_km2"]) for o in late], 90))
    peak_delta_km2 = late_peak - early_peak
    peak_delta_pct = (peak_delta_km2 / early_peak * 100.0) if early_peak > 0 else 0.0

    early_veg = float(np.mean([float(o.get("vegetation_proxy") or 0.0) for o in early]))
    late_veg = float(np.mean([float(o.get("vegetation_proxy") or 0.0) for o in late]))
    veg_delta = late_veg - early_veg

    # Screening signal (NOT a legal finding)
    if peak_delta_pct <= -15.0 and reference_area_km2 > 0:
        screening_status = "priority_field_verification"
        summary = (
            f"Peak mapped water extent decreased by {abs(peak_delta_pct):.1f}% between the earlier and recent "
            "monitoring periods. Potential boundary-zone land-cover change warrants field verification."
        )
    elif peak_delta_pct <= -7.0 or veg_delta >= 0.08:
        screening_status = "monitor_boundary"
        summary = (
            "Moderate contraction in peak mapped extent or increased shoreline vegetation signal detected. "
            "Continue satellite monitoring and compare with seasonal rainfall records."
        )
    else:
        screening_status = "no_significant_shift"
        summary = "No persistent contraction of peak mapped boundary extent detected across the available record."

    return {
        "model_version": MODEL_VERSION,
        "status": "ok",
        "early_period": f"{early[0]['observation_date'][:10]} to {early[-1]['observation_date'][:10]}",
        "recent_period": f"{late[0]['observation_date'][:10]} to {late[-1]['observation_date'][:10]}",
        "early_peak_area_km2": round(early_peak, 3),
        "recent_peak_area_km2": round(late_peak, 3),
        "peak_extent_delta_km2": round(peak_delta_km2, 3),
        "peak_extent_delta_pct": round(peak_delta_pct, 2),
        "shoreline_vegetation_delta": round(veg_delta, 4),
        "screening_status": screening_status,
        "summary": summary,
        "disclaimer": LEGAL_DISCLAIMER,
    }
