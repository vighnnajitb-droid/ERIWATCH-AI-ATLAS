"""Satellite image processing module structured around Copernicus Sentinel-2 L2A bands.

Uses Rasterio if available for GeoTIFF reading, and falls back seamlessly to local multi-band
NumPy `.npz` archives so processing runs cleanly on Windows without native GDAL binaries.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.intelligence.water_detection import (
    classify_water_pixels,
    compute_mndwi,
    compute_ndwi,
)

MODEL_VERSION = "satellite_processor_v1.0"

SENTINEL2_BAND_SPEC = [
    {"band": "B02", "name": "Blue", "wavelength_nm": 490, "resolution_m": 10, "use": "Water quality / algal proxy"},
    {"band": "B03", "name": "Green", "wavelength_nm": 560, "resolution_m": 10, "use": "NDWI & MNDWI numerator"},
    {"band": "B04", "name": "Red", "wavelength_nm": 665, "resolution_m": 10, "use": "Turbidity (NDTI) & vegetation (NDVI)"},
    {"band": "B08", "name": "NIR", "wavelength_nm": 842, "resolution_m": 10, "use": "NDWI denominator & NDVI numerator"},
    {"band": "B11", "name": "SWIR1", "wavelength_nm": 1610, "resolution_m": 20, "use": "MNDWI denominator (resampled to 10m)"},
    {"band": "SCL", "name": "Scene Classification Layer", "wavelength_nm": None, "resolution_m": 20, "use": "Cloud & shadow masking"},
]

# SCL classes flagged as cloud/shadow/invalid:
# 3 = cloud shadow, 8 = cloud medium probability, 9 = cloud high probability, 10 = thin cirrus
SCL_INVALID_CLASSES = (0, 1, 3, 8, 9, 10)


def generate_synthetic_sentinel2_scene(
    output_path: Path,
    fill_ratio: float,
    cloud_fraction: float = 0.06,
    size: int = 96,
    seed: int = 42,
    turbidity_level: float = 0.25,
    veg_ring_strength: float = 0.3,
) -> Dict[str, Any]:
    """Generate a reproducible Sentinel-2-structured multi-band test raster (.npz).

    Clearly tagged as `synthetic_test_raster` in metadata so it is never misrepresented
    as real Copernicus satellite imagery.
    """
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size]
    cy, cx = size / 2.0, size / 2.0
    ny = (yy - cy) / (size * 0.42)
    nx = (xx - cx) / (size * 0.45)

    # Organic water-body shape
    angle = np.arctan2(ny, nx)
    shape_mod = 1.0 + 0.13 * np.sin(3 * angle + 0.6) + 0.07 * np.cos(2 * angle - 0.3)
    dist = np.sqrt(nx ** 2 + ny ** 2) / shape_mod
    radius = float(np.clip(np.sqrt(max(fill_ratio, 0.05)) * 0.85, 0.22, 0.92))
    water_truth = dist < radius
    shoreline = (dist >= radius) & (dist < radius + 0.14)

    # Realistic surface reflectance values (0.0 - 1.0)
    blue = np.full((size, size), 0.11, dtype=np.float32) + rng.normal(0, 0.01, (size, size)).astype(np.float32)
    green = np.full((size, size), 0.14, dtype=np.float32) + rng.normal(0, 0.01, (size, size)).astype(np.float32)
    red = np.full((size, size), 0.16, dtype=np.float32) + rng.normal(0, 0.012, (size, size)).astype(np.float32)
    nir = np.full((size, size), 0.28, dtype=np.float32) + rng.normal(0, 0.015, (size, size)).astype(np.float32)
    swir = np.full((size, size), 0.26, dtype=np.float32) + rng.normal(0, 0.015, (size, size)).astype(np.float32)

    # Water spectral signature: higher green than NIR/SWIR
    green[water_truth] = 0.095 + 0.04 * turbidity_level + rng.normal(0, 0.008, int(np.sum(water_truth)))
    blue[water_truth] = 0.075 + 0.02 * turbidity_level + rng.normal(0, 0.007, int(np.sum(water_truth)))
    red[water_truth] = 0.055 + 0.07 * turbidity_level + rng.normal(0, 0.007, int(np.sum(water_truth)))
    nir[water_truth] = 0.028 + 0.015 * turbidity_level + rng.normal(0, 0.005, int(np.sum(water_truth)))
    swir[water_truth] = 0.018 + rng.normal(0, 0.004, int(np.sum(water_truth)))

    # Vegetation ring around shoreline
    if np.any(shoreline):
        nir[shoreline] += 0.14 * veg_ring_strength
        green[shoreline] += 0.02 * veg_ring_strength
        red[shoreline] -= 0.03 * veg_ring_strength

    # Cloud & shadow mask (SCL)
    scl = np.full((size, size), 4, dtype=np.uint8)  # 4 = vegetation / land
    scl[water_truth] = 6  # 6 = water
    if cloud_fraction > 0.01:
        num_clouds = max(1, int(round(cloud_fraction * 10)))
        for _ in range(num_clouds):
            cl_y = float(rng.uniform(0.1 * size, 0.9 * size))
            cl_x = float(rng.uniform(0.1 * size, 0.9 * size))
            cl_r = float(rng.uniform(0.05, 0.11) * size)
            c_mask = (yy - cl_y) ** 2 + (xx - cl_x) ** 2 <= cl_r ** 2
            s_mask = (yy - (cl_y + cl_r * 0.6)) ** 2 + (xx - (cl_x + cl_r * 0.6)) ** 2 <= (cl_r * 0.7) ** 2
            scl[c_mask] = 9  # high-probability cloud
            scl[s_mask & ~c_mask] = 3  # cloud shadow
            green[c_mask] = 0.72
            red[c_mask] = 0.70
            blue[c_mask] = 0.74
            nir[c_mask] = 0.76
            swir[c_mask] = 0.48

    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_path,
        B02=np.clip(blue, 0.001, 1.0),
        B03=np.clip(green, 0.001, 1.0),
        B04=np.clip(red, 0.001, 1.0),
        B08=np.clip(nir, 0.001, 1.0),
        B11=np.clip(swir, 0.001, 1.0),
        SCL=scl,
        pixel_size_m=np.array([20.0], dtype=np.float32),
    )

    return {
        "file_path": str(output_path),
        "size": [size, size],
        "pixel_size_m": 20.0,
        "data_source_type": "synthetic_test_raster",
    }


def _downsample_grid(arr: np.ndarray, step: int = 2) -> List[List[float]]:
    small = arr[::step, ::step]
    return [[round(float(v), 3) for v in row] for row in small]


def process_satellite_scene(
    scene_path: Path,
    ndwi_threshold: Optional[float] = None,
    mndwi_threshold: Optional[float] = None,
    pixel_size_m_override: Optional[float] = None,
) -> Dict[str, Any]:
    """Load a Sentinel-2-structured scene (.npz or .tif via rasterio), apply SCL cloud mask,
    compute NDWI and MNDWI, classify water pixels, and return structured metrics + previews.
    """
    if scene_path.suffix.lower() in (".tif", ".tiff"):
        try:
            import rasterio  # type: ignore

            with rasterio.open(scene_path) as src:
                bands = src.read()
                b02, b03, b04, b08, b11 = bands[0], bands[1], bands[2], bands[3], bands[4]
                scl = bands[5].astype(np.uint8) if bands.shape[0] >= 6 else np.full_like(b03, 4, dtype=np.uint8)
                pixel_size_m = float(abs(src.transform.a)) if pixel_size_m_override is None else pixel_size_m_override
        except ImportError as exc:
            raise RuntimeError("Rasterio is required to read GeoTIFF (.tif) rasters.") from exc
    else:
        data = np.load(scene_path)
        b02 = data["B02"]
        b03 = data["B03"]
        b04 = data["B04"]
        b08 = data["B08"]
        b11 = data["B11"]
        scl = data["SCL"]
        pixel_size_m = float(data["pixel_size_m"][0]) if pixel_size_m_override is None else pixel_size_m_override

    invalid_mask = np.isin(scl, SCL_INVALID_CLASSES)
    valid_mask = ~invalid_mask
    cloud_mask = np.isin(scl, (8, 9, 10))
    shadow_mask = scl == 3

    ndwi = compute_ndwi(b03, b08)
    mndwi = compute_mndwi(b03, b11)

    ndwi_water, ndwi_stats = classify_water_pixels(ndwi, valid_mask, ndwi_threshold, pixel_size_m)
    mndwi_water, mndwi_stats = classify_water_pixels(mndwi, valid_mask, mndwi_threshold, pixel_size_m)

    total_pixels = int(scl.size)
    cloud_pct = round(float(np.sum(cloud_mask)) / max(total_pixels, 1) * 100.0, 2)
    shadow_pct = round(float(np.sum(shadow_mask)) / max(total_pixels, 1) * 100.0, 2)
    valid_pct = round(float(np.sum(valid_mask)) / max(total_pixels, 1) * 100.0, 2)

    # Experimental water-quality spectral proxies on MNDWI water pixels
    denom_ndti = b04 + b03
    ndti = np.where(np.abs(denom_ndti) > 1e-6, (b04 - b03) / np.where(np.abs(denom_ndti) > 1e-6, denom_ndti, 1.0), 0.0)
    denom_ndvi = b08 + b04
    ndvi = np.where(np.abs(denom_ndvi) > 1e-6, (b08 - b04) / np.where(np.abs(denom_ndvi) > 1e-6, denom_ndvi, 1.0), 0.0)
    turbidity_proxy = round(float(np.mean(ndti[mndwi_water])) if np.any(mndwi_water) else 0.0, 4)
    vegetation_proxy = round(float(np.mean(ndvi[valid_mask])) if np.any(valid_mask) else 0.0, 4)

    quality_flag = "good" if cloud_pct < 15 else ("moderate" if cloud_pct < 35 else "poor")

    return {
        "model_version": MODEL_VERSION,
        "scene_file": scene_path.name,
        "dimensions": [int(scl.shape[0]), int(scl.shape[1])],
        "pixel_size_m": pixel_size_m,
        "quality": {
            "cloud_cover_pct": cloud_pct,
            "shadow_cover_pct": shadow_pct,
            "valid_pixel_pct": valid_pct,
            "quality_flag": quality_flag,
        },
        "ndwi": ndwi_stats,
        "mndwi": mndwi_stats,
        "experimental_spectral_proxies": {
            "turbidity_ndti_mean": turbidity_proxy,
            "vegetation_ndvi_mean": vegetation_proxy,
            "note": "Remote-sensing proxies only. Does NOT certify drinking-water safety or replace laboratory testing.",
        },
        "measurement_caveat": "Water-spread area represents horizontal surface extent only; depth and volume cannot be inferred from optical imagery alone.",
        "preview_grids": {
            "grid_size": int(scl.shape[0] // 2),
            "mndwi": _downsample_grid(mndwi, 2),
            "ndwi": _downsample_grid(ndwi, 2),
            "water_mask": _downsample_grid(mndwi_water.astype(np.float32), 2),
            "cloud_mask": _downsample_grid(invalid_mask.astype(np.float32), 2),
        },
    }


def compare_two_scenes(baseline_result: Dict[str, Any], comparison_result: Dict[str, Any]) -> Dict[str, Any]:
    """Compare two processed satellite scenes using MNDWI-derived water area."""
    base_area = baseline_result["mndwi"]["water_area_km2"]
    comp_area = comparison_result["mndwi"]["water_area_km2"]
    delta = comp_area - base_area
    pct = (delta / base_area * 100.0) if base_area > 0 else 0.0

    b_mask = np.array(baseline_result["preview_grids"]["water_mask"]) > 0.5
    c_mask = np.array(comparison_result["preview_grids"]["water_mask"]) > 0.5
    # 0 = non-water, 1 = persistent water, 2 = water gain, -1 = water loss
    change_grid = np.zeros_like(b_mask, dtype=int)
    change_grid[b_mask & c_mask] = 1
    change_grid[~b_mask & c_mask] = 2
    change_grid[b_mask & ~c_mask] = -1

    return {
        "baseline_scene": baseline_result["scene_file"],
        "comparison_scene": comparison_result["scene_file"],
        "baseline_area_km2": round(base_area, 4),
        "comparison_area_km2": round(comp_area, 4),
        "delta_area_km2": round(delta, 4),
        "delta_pct": round(pct, 2),
        "change_classification": "expansion" if pct > 5 else ("reduction" if pct < -5 else "stable"),
        "change_grid": change_grid.tolist(),
    }
