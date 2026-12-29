"""SQLite RTree spatial index builder and true polygon-vs-viewport intersection helpers.

Populates `wb_rtree(id, min_lon, max_lon, min_lat, max_lat)` using the exact polygon
bounding box stored in `water_body_boundaries.geojson` (NOT centroid approximations)
and maps `wb_rtree_map(rtree_id, water_body_id)`.
"""

import json
import sqlite3
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from shapely.geometry import box, shape

from app.core.config import BASE_DIR

_VIEWPORT_CACHE: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_MAX_CACHE_ENTRIES = 64


def get_sqlite_path() -> Path:
    return BASE_DIR / "eriwatch.db"


def cache_get(key: str) -> Optional[Dict[str, Any]]:
    if key in _VIEWPORT_CACHE:
        _VIEWPORT_CACHE.move_to_end(key)
        return _VIEWPORT_CACHE[key]
    return None


def cache_set(key: str, value: Dict[str, Any]) -> None:
    _VIEWPORT_CACHE[key] = value
    _VIEWPORT_CACHE.move_to_end(key)
    while len(_VIEWPORT_CACHE) > _MAX_CACHE_ENTRIES:
        _VIEWPORT_CACHE.popitem(last=False)


def cache_clear() -> None:
    _VIEWPORT_CACHE.clear()


def _extract_bbox_from_geojson(geojson_obj: Dict[str, Any]) -> Optional[Tuple[float, float, float, float]]:
    """Fast recursive coordinate scan to compute (min_lon, max_lon, min_lat, max_lat)."""
    min_lon = min_lat = float("inf")
    max_lon = max_lat = float("-inf")
    found = False

    def _walk(node: Any) -> None:
        nonlocal min_lon, max_lon, min_lat, max_lat, found
        if not isinstance(node, list) or not node:
            return
        if isinstance(node[0], (int, float)):
            lon = float(node[0])
            lat = float(node[1])
            if lon < min_lon:
                min_lon = lon
            if lon > max_lon:
                max_lon = lon
            if lat < min_lat:
                min_lat = lat
            if lat > max_lat:
                max_lat = lat
            found = True
        else:
            for child in node:
                _walk(child)

    _walk(geojson_obj.get("coordinates"))
    if not found:
        return None
    return (min_lon, max_lon, min_lat, max_lat)


def rebuild_rtree_index(db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Create and populate SQLite RTree index over all active polygon boundaries."""
    target = db_path or get_sqlite_path()
    conn = sqlite3.connect(str(target))
    try:
        read_cur = conn.cursor()
        write_cur = conn.cursor()
        write_cur.execute("CREATE VIRTUAL TABLE IF NOT EXISTS wb_rtree USING rtree(id, min_lon, max_lon, min_lat, max_lat)")
        write_cur.execute(
            """
            CREATE TABLE IF NOT EXISTS wb_rtree_map (
                rtree_id INTEGER PRIMARY KEY,
                water_body_id TEXT UNIQUE NOT NULL
            )
            """
        )
        write_cur.execute("DELETE FROM wb_rtree")
        write_cur.execute("DELETE FROM wb_rtree_map")

        indexed = 0
        skipped = 0
        batch_rtree: List[Tuple[int, float, float, float, float]] = []
        batch_map: List[Tuple[int, str]] = []

        for rid, (wb_id, geo_raw) in enumerate(
            read_cur.execute("SELECT water_body_id, geojson FROM water_body_boundaries WHERE is_active = 1"), start=1
        ):
            try:
                g = json.loads(geo_raw) if isinstance(geo_raw, str) else geo_raw
                bb = _extract_bbox_from_geojson(g) if g else None
            except Exception:
                bb = None
            if not bb:
                skipped += 1
                continue
            batch_rtree.append((rid, bb[0], bb[1], bb[2], bb[3]))
            batch_map.append((rid, wb_id))
            indexed += 1
            if len(batch_rtree) >= 5000:
                write_cur.executemany("INSERT INTO wb_rtree VALUES (?, ?, ?, ?, ?)", batch_rtree)
                write_cur.executemany("INSERT INTO wb_rtree_map VALUES (?, ?)", batch_map)
                batch_rtree.clear()
                batch_map.clear()

        if batch_rtree:
            write_cur.executemany("INSERT INTO wb_rtree VALUES (?, ?, ?, ?, ?)", batch_rtree)
            write_cur.executemany("INSERT INTO wb_rtree_map VALUES (?, ?)", batch_map)

        conn.commit()
        cache_clear()
        return {"indexed": indexed, "skipped": skipped, "db_path": str(target)}
    finally:
        conn.close()


def rtree_intersect_candidates(
    min_lon: float,
    min_lat: float,
    max_lon: float,
    max_lat: float,
    db_path: Optional[Path] = None,
) -> Optional[List[str]]:
    """Return water_body_ids whose polygon bboxes intersect the viewport using SQLite RTree."""
    target = db_path or get_sqlite_path()
    if not target.exists():
        return None
    conn = sqlite3.connect(str(target))
    try:
        cur = conn.cursor()
        exists = cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='wb_rtree'"
        ).fetchone()
        if not exists:
            return None
        rows = cur.execute(
            """
            SELECT m.water_body_id
            FROM wb_rtree r
            JOIN wb_rtree_map m ON m.rtree_id = r.id
            WHERE r.max_lon >= ? AND r.min_lon <= ?
              AND r.max_lat >= ? AND r.min_lat <= ?
            """,
            (min_lon, max_lon, min_lat, max_lat),
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()


def polygon_intersects_viewport(
    geojson_obj: Dict[str, Any],
    min_lon: float,
    min_lat: float,
    max_lon: float,
    max_lat: float,
) -> bool:
    """Exact Shapely polygon-vs-viewport intersection test (handles inside, edge-crossing, overlapping)."""
    try:
        vp = box(min_lon, min_lat, max_lon, max_lat)
        geom = shape(geojson_obj)
        return bool(geom.intersects(vp))
    except Exception:
        return False
