"""Experimental satellite-derived water-quality spectral proxy module.

IMPORTANT:
These indicators are remote-sensing spectral proxies only (e.g., NDTI, NDVI, NDCI-like ratios).
They are NOT laboratory-confirmed water quality measurements and MUST NEVER be used to
certify drinking-water safety.
"""

from typing import Any, Dict, List

MODEL_VERSION = "water_quality_proxy_v1.0"
DISCLAIMER = (
    "Experimental remote-sensing spectral proxies only. Not equivalent to laboratory testing. "
    "ERIWATCH AI does NOT certify drinking-water safety."
)


def summarize_water_quality_proxies(observations: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Summarize latest and historical spectral water-quality proxies."""
    if not observations:
        return {"model_version": MODEL_VERSION, "status": "no_data", "disclaimer": DISCLAIMER}

    ordered = sorted(observations, key=lambda x: x["observation_date"])
    latest = ordered[-1]

    turb = float(latest.get("turbidity_proxy") or 0.0)
    veg = float(latest.get("vegetation_proxy") or 0.0)
    algal = float(latest.get("algal_proxy") or 0.0)

    def _band_label(val: float, mod: float, high: float) -> str:
        if val >= high:
            return "elevated_proxy"
        if val >= mod:
            return "moderate_proxy"
        return "low_proxy"

    return {
        "model_version": MODEL_VERSION,
        "status": "ok",
        "observation_date": latest["observation_date"],
        "methodology": "Sentinel-2 surface reflectance spectral proxies: NDTI=(B04-B03)/(B04+B03) for turbidity, NDVI=(B08-B04)/(B08+B04) for surface vegetation, and green/red normalized ratio for algal screening.",
        "indicators": {
            "turbidity_proxy": {
                "value": round(turb, 4),
                "classification": _band_label(turb, 0.05, 0.14),
                "index": "NDTI",
            },
            "surface_vegetation_proxy": {
                "value": round(veg, 4),
                "classification": _band_label(veg, 0.22, 0.35),
                "index": "NDVI",
            },
            "algal_bloom_proxy": {
                "value": round(algal, 4),
                "classification": _band_label(algal, 0.08, 0.18),
                "index": "NDCI-like proxy",
            },
        },
        "disclaimer": DISCLAIMER,
    }
