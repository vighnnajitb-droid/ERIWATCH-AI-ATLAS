"""Water spectral index computation and pixel classification.

Implements standard Copernicus Sentinel-2 spectral water indices:
  NDWI  = (Green - NIR) / (Green + NIR)      [McFeeters 1996: (B03 - B08) / (B03 + B08)]
  MNDWI = (Green - SWIR1) / (Green + SWIR1)  [Xu 2006: (B03 - B11) / (B03 + B11)]

NOTE: Water-spread area derived from optical imagery measures horizontal surface extent ONLY.
It does NOT directly measure water depth, water level, or stored volume.
"""

from typing import Dict, Optional, Tuple

import numpy as np

MODEL_VERSION = "water_detection_v1.0"
EPS = 1e-6


def compute_ndwi(green: np.ndarray, nir: np.ndarray) -> np.ndarray:
    """Compute Normalized Difference Water Index (NDWI = (Green - NIR) / (Green + NIR))."""
    g = green.astype(np.float32)
    n = nir.astype(np.float32)
    denom = g + n
    ndwi = np.where(np.abs(denom) > EPS, (g - n) / np.where(np.abs(denom) > EPS, denom, 1.0), 0.0)
    return np.clip(ndwi, -1.0, 1.0)


def compute_mndwi(green: np.ndarray, swir: np.ndarray) -> np.ndarray:
    """Compute Modified Normalized Difference Water Index (MNDWI = (Green - SWIR) / (Green + SWIR))."""
    g = green.astype(np.float32)
    s = swir.astype(np.float32)
    denom = g + s
    mndwi = np.where(np.abs(denom) > EPS, (g - s) / np.where(np.abs(denom) > EPS, denom, 1.0), 0.0)
    return np.clip(mndwi, -1.0, 1.0)


def compute_otsu_threshold(values: np.ndarray, bins: int = 128) -> float:
    """Compute Otsu optimal threshold on finite values in [-1, 1]."""
    flat = values[np.isfinite(values)]
    if flat.size < 16 or float(np.std(flat)) < 1e-4:
        return 0.0
    hist, bin_edges = np.histogram(flat, bins=bins, range=(-1.0, 1.0))
    hist = hist.astype(np.float64)
    total = hist.sum()
    if total <= 0:
        return 0.0
    prob = hist / total
    centers = (bin_edges[:-1] + bin_edges[1:]) * 0.5
    omega = np.cumsum(prob)
    mu = np.cumsum(prob * centers)
    mu_t = mu[-1]
    denom = omega * (1.0 - omega)
    sigma_b2 = np.where(denom > 1e-12, ((mu_t * omega - mu) ** 2) / np.where(denom > 1e-12, denom, 1.0), 0.0)
    idx = int(np.argmax(sigma_b2))
    return float(np.clip(centers[idx], -0.35, 0.55))


def classify_water_pixels(
    index_array: np.ndarray,
    valid_mask: Optional[np.ndarray] = None,
    threshold: Optional[float] = None,
    pixel_size_m: float = 10.0,
) -> Tuple[np.ndarray, Dict[str, float]]:
    """Classify water pixels from NDWI/MNDWI array and calculate surface water area (km²)."""
    if valid_mask is None:
        valid_mask = np.isfinite(index_array)
    else:
        valid_mask = valid_mask & np.isfinite(index_array)

    valid_vals = index_array[valid_mask]
    used_threshold = float(threshold) if threshold is not None else compute_otsu_threshold(valid_vals)
    water_mask = (index_array > used_threshold) & valid_mask

    pixel_area_km2 = (pixel_size_m * pixel_size_m) / 1_000_000.0
    water_pixels = int(np.sum(water_mask))
    valid_pixels = int(np.sum(valid_mask))
    total_pixels = int(index_array.size)

    water_area_km2 = water_pixels * pixel_area_km2
    water_fraction = (water_pixels / valid_pixels) if valid_pixels > 0 else 0.0

    stats = {
        "threshold_used": round(used_threshold, 4),
        "water_pixels": water_pixels,
        "valid_pixels": valid_pixels,
        "total_pixels": total_pixels,
        "pixel_size_m": pixel_size_m,
        "water_area_km2": round(water_area_km2, 4),
        "water_fraction_pct": round(water_fraction * 100.0, 2),
        "index_mean": round(float(np.mean(valid_vals)) if valid_vals.size else 0.0, 4),
        "index_water_mean": round(float(np.mean(index_array[water_mask])) if water_pixels else 0.0, 4),
        "index_min": round(float(np.min(valid_vals)) if valid_vals.size else 0.0, 4),
        "index_max": round(float(np.max(valid_vals)) if valid_vals.size else 0.0, 4),
    }
    return water_mask, stats
