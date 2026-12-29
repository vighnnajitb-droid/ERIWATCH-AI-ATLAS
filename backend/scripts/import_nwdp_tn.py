"""Streaming, batched, EPSG:7755 -> EPSG:4326 importer for official NWDP Tamil Nadu GeoJSON ZIP.

Uses:
- `ijson` for constant-memory streaming over `wb_sac_tn.GeoJSON` (~394 MB uncompressed)
- `pyproj.Transformer` for accurate EPSG:7755 -> EPSG:4326 coordinate reprojection
- `shapely` for geometry validation & documented `buffer(0)` repair
- SHA-256 verification before parsing
- Batched commits with safe rollback and idempotent `(source_dataset, source_feature_id)` dedup

Usage (Windows PowerShell):
    cd backend
    .\\.venv\\Scripts\\python.exe scripts\\import_nwdp_tn.py --dry-run
    .\\.venv\\Scripts\\python.exe scripts\\import_nwdp_tn.py --batch-size 1000
"""

import argparse
import hashlib
import json
import sys
import time
import zipfile
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import ijson
from pyproj import Transformer
from shapely.geometry import MultiPolygon, Polygon, mapping, shape

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import models
from app.db.session import Base, SessionLocal, engine
from app.intelligence.geo_ingestion import ensure_south_india_schema_and_registry

EXPECTED_SHA256 = "e1b719478c8885ca2d26d88375f87364715edb288ca17e8c62a4c7faf3495ca3"
DATASET_KEY = "nwdp_wb_tn"
SOURCE_CRS = "EPSG:7755"
TARGET_CRS = "EPSG:4326"
DEFAULT_ZIP = BACKEND_DIR / "downloads" / "wb_tn_geojson.zip"


def _json_clean(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _json_clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_clean(v) for v in obj]
    return obj


def _compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _reproject_coords(coords: Any, transformer: Transformer) -> Any:
    if not coords:
        return coords
    if isinstance(coords[0], (int, float, Decimal)):
        x = float(coords[0])
        y = float(coords[1])
        lon, lat = transformer.transform(x, y)
        return [round(lon, 6), round(lat, 6)]
    return [_reproject_coords(c, transformer) for c in coords]


def _normalize_category(level_iii: Optional[str]) -> str:
    raw = (level_iii or "").strip().lower()
    if "reservoir" in raw or "barrage" in raw:
        return "reservoir"
    if "lake" in raw or "pond" in raw or "tank" in raw:
        return "tank" if "tank" in raw else ("lake" if "lake" in raw else "pond")
    if "wetland" in raw or "marsh" in raw or "swamp" in raw:
        return "wetland"
    if "lagoon" in raw or "backwater" in raw:
        return "backwater"
    if "estuar" in raw or "creek" in raw:
        return "estuary"
    if "river" in raw or "stream" in raw:
        return "river_polygon"
    return raw.replace("/", "_").replace(" ", "_") if raw else "water_body"


def _validate_and_reproject_geometry(
    raw_geom: Dict[str, Any],
    transformer: Transformer,
) -> Tuple[Optional[Dict[str, Any]], Optional[float], Optional[float], bool, Optional[str]]:
    """Reproject EPSG:7755 geometry -> EPSG:4326 and validate with Shapely."""
    try:
        gtype = raw_geom.get("type")
        if gtype not in ("Polygon", "MultiPolygon"):
            return None, None, None, False, f"unsupported_type:{gtype}"
        reproj_dict = {
            "type": gtype,
            "coordinates": _reproject_coords(raw_geom.get("coordinates", []), transformer),
        }
        geom = shape(reproj_dict)
    except Exception as exc:
        return None, None, None, False, f"reproject_error:{exc}"

    if geom.is_empty:
        return None, None, None, False, "empty_geometry"

    repaired = False
    if not geom.is_valid:
        geom = geom.buffer(0)
        repaired = True
        if geom.is_empty or not geom.is_valid:
            return None, None, None, True, "invalid_after_repair"

    if not isinstance(geom, (Polygon, MultiPolygon)):
        return None, None, None, repaired, f"repaired_type:{geom.geom_type}"

    # Sanity check WGS84 bounds for Tamil Nadu region (lat 7–15, lon 75–82)
    minx, miny, maxx, maxy = geom.bounds
    if not (74.0 <= minx <= 83.0 and 74.0 <= maxx <= 83.0 and 6.0 <= miny <= 16.0 and 6.0 <= maxy <= 16.0):
        return None, None, None, repaired, f"out_of_bounds:{minx:.2f},{miny:.2f}"

    centroid = geom.centroid
    # Round reprojected coords to 6 decimals (~0.11m precision) to keep DB lean
    def _round_geo(c):
        if not c:
            return c
        if isinstance(c[0], (int, float)):
            return [round(c[0], 6), round(c[1], 6)]
        return [_round_geo(x) for x in c]

    mapped = mapping(geom)
    mapped = {"type": mapped["type"], "coordinates": _round_geo(mapped["coordinates"])}
    return mapped, round(float(centroid.y), 6), round(float(centroid.x), 6), repaired, None


def run_import(
    zip_path: Path,
    dry_run: bool = False,
    batch_size: int = 1000,
    limit: Optional[int] = None,
    verify_sha: bool = True,
) -> Dict[str, Any]:
    t0 = time.time()
    if not zip_path.exists():
        raise FileNotFoundError(f"Archive not found: {zip_path}")

    actual_sha = _compute_sha256(zip_path) if verify_sha else "skipped"
    if verify_sha and actual_sha != EXPECTED_SHA256:
        raise RuntimeError(f"SHA-256 mismatch! Expected {EXPECTED_SHA256}, got {actual_sha}")

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    ensure_south_india_schema_and_registry(db)

    # Preload existing source_feature_ids for idempotent O(1) dedup
    existing_fids: Set[str] = {
        row[0]
        for row in db.query(models.WaterBody.source_feature_id)
        .filter(models.WaterBody.source_dataset == DATASET_KEY, models.WaterBody.source_feature_id.isnot(None))
        .all()
    }
    seen_in_file: Set[str] = set()

    transformer = Transformer.from_crs(SOURCE_CRS, TARGET_CRS, always_xy=True)

    source_count = 0
    valid_count = 0
    repaired_count = 0
    invalid_count = 0
    reproject_fail_count = 0
    duplicate_count = 0
    unnamed_count = 0
    imported_count = 0
    raw_geom_bytes_est = 0
    categories = Counter()
    errors_sample: List[str] = []

    now = datetime.now(timezone.utc)
    wb_batch: List[Dict[str, Any]] = []
    bnd_batch: List[Dict[str, Any]] = []

    def _flush_batch():
        nonlocal imported_count
        if dry_run or not wb_batch:
            wb_batch.clear()
            bnd_batch.clear()
            return
        try:
            db.bulk_insert_mappings(models.WaterBody, wb_batch)
            db.bulk_insert_mappings(models.WaterBodyBoundary, bnd_batch)
            db.commit()
            imported_count += len(wb_batch)
        except Exception as exc:
            db.rollback()
            raise RuntimeError(f"Batch commit failed around feature #{source_count}: {exc}") from exc
        finally:
            wb_batch.clear()
            bnd_batch.clear()

    with zipfile.ZipFile(zip_path, "r") as zf:
        entry = next((n for n in zf.namelist() if n.lower().endswith((".geojson", ".json"))), None)
        if not entry:
            raise ValueError("ZIP archive contains no GeoJSON entry.")

        with zf.open(entry, "r") as fh:
            for feat in ijson.items(fh, "features.item"):
                source_count += 1
                if limit and source_count > limit:
                    source_count -= 1
                    break

                props = _json_clean(feat.get("properties") or {})
                raw_fid = props.get("id") if props.get("id") is not None else props.get("objectid_1")
                src_fid = str(raw_fid) if raw_fid is not None else f"row-{source_count}"

                if src_fid in existing_fids or src_fid in seen_in_file:
                    duplicate_count += 1
                    continue
                seen_in_file.add(src_fid)

                raw_geom = feat.get("geometry")
                if not raw_geom:
                    invalid_count += 1
                    if len(errors_sample) < 15:
                        errors_sample.append(f"id={src_fid}: missing geometry")
                    continue

                reproj_geom, c_lat, c_lon, was_repaired, err = _validate_and_reproject_geometry(raw_geom, transformer)
                if err:
                    if err.startswith("reproject_error") or err.startswith("out_of_bounds"):
                        reproject_fail_count += 1
                    else:
                        invalid_count += 1
                    if len(errors_sample) < 15:
                        errors_sample.append(f"id={src_fid}: {err}")
                    continue

                valid_count += 1
                if was_repaired:
                    repaired_count += 1

                wetname = str(props.get("wetname") or "").strip()
                if not wetname:
                    unnamed_count += 1
                level_iii = str(props.get("level_iii") or "Water Body").strip()
                display_name = wetname if wetname else f"Unnamed {level_iii} (NWIC #{src_fid})"
                category = _normalize_category(level_iii)
                categories[category] += 1

                area_ha = float(props.get("area_ha") or 0.0)
                area_km2 = round(area_ha / 100.0, 5)
                shape_len_m = float(props.get("shape_length") or 0.0)
                perim_km = round(shape_len_m / 1000.0, 4)

                wb_id = f"NWIC-TN-{src_fid}"

                if dry_run:
                    raw_geom_bytes_est += len(json.dumps(reproj_geom)) + 360
                else:
                    wb_batch.append({
                        "id": wb_id,
                        "name": display_name[:255],
                        "district": "Unknown",
                        "state": "Tamil Nadu",
                        "basin": str(props.get("ds_name") or "Unassigned Basin")[:128],
                        "category": category[:64],
                        "latitude": c_lat,
                        "longitude": c_lon,
                        "reference_area_km2": area_km2,
                        "data_source_type": "real",
                        "source_dataset": DATASET_KEY,
                        "source_feature_id": src_fid,
                        "provenance_type": "official_source",
                        "verification_status": "source_mapped",
                        "original_crs": SOURCE_CRS,
                        "import_date": now,
                        "monitoring_status": "inventory_only",
                        "source_notes": f"Official NWIC Surface Waterbodies archive (SHA-256: {actual_sha[:16]}…). Reprojected {SOURCE_CRS}->{TARGET_CRS}. Repaired={was_repaired}. District not provided in source.",
                        "source_properties": props,
                        "created_at": now,
                        "updated_at": now,
                    })
                    bnd_batch.append({
                        "water_body_id": wb_id,
                        "version": 1,
                        "geojson": reproj_geom,
                        "area_km2": area_km2,
                        "perimeter_km": perim_km,
                        "source": DATASET_KEY,
                        "is_active": True,
                        "captured_at": now,
                    })
                    if len(wb_batch) >= batch_size:
                        _flush_batch()
                        print(f"  [PROGRESS] processed={source_count:,} imported={imported_count:,} elapsed={time.time()-t0:.1f}s", flush=True)

    _flush_batch()

    if not dry_run:
        reg = db.query(models.DatasetRegistry).filter(models.DatasetRegistry.dataset_key == DATASET_KEY).first()
        if reg:
            total_official_tn = (
                db.query(models.WaterBody)
                .filter(models.WaterBody.source_dataset == DATASET_KEY)
                .count()
            )
            reg.feature_count = total_official_tn
            reg.import_status = "imported"
            reg.download_date = now
            reg.crs = f"{SOURCE_CRS} -> {TARGET_CRS}"
            reg.known_limitations = (
                f"Imported {total_official_tn:,} official MultiPolygon features from wb_tn_geojson.zip "
                f"(SHA-256: {actual_sha[:16]}…). District attribute absent in source (stored as 'Unknown'). "
                "Unnamed features preserved without inventing names. Historical satellite time series unavailable for inventory-only records."
            )
        db.add(
            models.AuditLog(
                actor="import_nwdp_tn_cli",
                actor_role="system",
                action="IMPORT_NWDP_TN_FULL",
                entity_type="dataset",
                entity_id=DATASET_KEY,
                details={
                    "source_count": source_count,
                    "imported": imported_count,
                    "repaired": repaired_count,
                    "duplicates": duplicate_count,
                    "invalid": invalid_count,
                    "reproject_fail": reproject_fail_count,
                },
            )
        )
        db.commit()

    db.close()

    elapsed = round(time.time() - t0, 2)
    est_db_mb = round((raw_geom_bytes_est * 1.25) / (1024 * 1024), 1) if dry_run else None
    summary = {
        "dry_run": dry_run,
        "archive_sha256": actual_sha,
        "source_count": source_count,
        "valid_count": valid_count,
        "repaired_count": repaired_count,
        "invalid_count": invalid_count,
        "reproject_fail_count": reproject_fail_count,
        "duplicate_count": duplicate_count,
        "unnamed_count": unnamed_count,
        "imported_count": imported_count,
        "estimated_sqlite_mb": est_db_mb,
        "top_categories": dict(categories.most_common(12)),
        "elapsed_seconds": elapsed,
        "errors_sample": errors_sample,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Stream-import official NWDP Tamil Nadu Surface Waterbodies ZIP.")
    parser.add_argument("--file", default=str(DEFAULT_ZIP), help="Path to wb_tn_geojson.zip")
    parser.add_argument("--dry-run", action="store_true", help="Validate without inserting rows")
    parser.add_argument("--batch-size", type=int, default=1000, help="Rows per DB transaction batch")
    parser.add_argument("--limit", type=int, default=None, help="Optional cap for testing")
    args = parser.parse_args()

    res = run_import(Path(args.file), dry_run=args.dry_run, batch_size=args.batch_size, limit=args.limit)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
