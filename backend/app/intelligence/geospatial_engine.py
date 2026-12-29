"""Geospatial utilities for polygon validation, geodesic area/perimeter, and buffering."""

import math
from typing import Any, Dict, List, Tuple

from shapely.geometry import Point, Polygon, shape

EARTH_RADIUS_M = 6_371_008.8


def make_ellipse_polygon(
    lat: float,
    lon: float,
    radius_lat_km: float,
    radius_lon_km: float,
    points: int = 24,
    irregularity: float = 0.12,
    phase: float = 0.0,
) -> Dict[str, Any]:
    """Generate a closed GeoJSON Polygon approximating a water-body or catchment outline."""
    d_lat = radius_lat_km / 111.32
    d_lon = radius_lon_km / (111.32 * max(math.cos(math.radians(lat)), 0.1))
    coords: List[List[float]] = []
    for i in range(points):
        theta = 2.0 * math.pi * i / points
        mod = 1.0 + irregularity * math.sin(3 * theta + phase) + (irregularity * 0.5) * math.cos(2 * theta - phase)
        p_lon = round(lon + math.cos(theta) * d_lon * mod, 6)
        p_lat = round(lat + math.sin(theta) * d_lat * mod, 6)
        coords.append([p_lon, p_lat])
    coords.append(coords[0])
    return {"type": "Polygon", "coordinates": [coords]}


def validate_geojson_polygon(geojson: Dict[str, Any]) -> Tuple[bool, str]:
    """Validate that a GeoJSON dictionary is a valid Polygon geometry."""
    try:
        geom = shape(geojson)
        if not isinstance(geom, Polygon):
            return False, "Geometry must be a GeoJSON Polygon."
        if not geom.is_valid:
            return False, "Polygon geometry is self-intersecting or invalid."
        if geom.is_empty:
            return False, "Polygon geometry is empty."
        return True, "Valid polygon."
    except Exception as exc:
        return False, f"Invalid GeoJSON: {exc}"


def polygon_area_and_perimeter_km(geojson: Dict[str, Any]) -> Tuple[float, float]:
    """Compute approximate planar area (km²) and perimeter (km) using local equirectangular projection."""
    geom = shape(geojson)
    if not isinstance(geom, Polygon) or geom.is_empty:
        return 0.0, 0.0
    centroid = geom.centroid
    lat0_rad = math.radians(centroid.y)
    m_per_deg_lat = 111_320.0
    m_per_deg_lon = 111_320.0 * max(math.cos(lat0_rad), 0.1)

    ring = list(geom.exterior.coords)
    pts_m = [((x - centroid.x) * m_per_deg_lon, (y - centroid.y) * m_per_deg_lat) for x, y in ring]
    projected = Polygon(pts_m)
    area_km2 = projected.area / 1_000_000.0
    perimeter_km = projected.length / 1_000.0
    return round(area_km2, 4), round(perimeter_km, 4)


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two WGS84 coordinates in kilometers."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    return round((2.0 * EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))) / 1000.0, 4)


def validate_coordinates(lat: float, lon: float) -> bool:
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def point_in_polygon(lat: float, lon: float, geojson: Dict[str, Any]) -> bool:
    geom = shape(geojson)
    return bool(geom.contains(Point(lon, lat)))
