"""Generic streaming EPSG:7755 -> EPSG:4326 importer for any official NWIC state GeoJSON ZIP."""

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
from app.intelligence.spatial_index import rebuild_rtree_index

SOURCE_CRS = "EPSG:7755"
TARGET_CRS = "EPSG:4326"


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
        lon, lat = transformer.transform(float(coords[0]), float(coords[1]))
        return [round(lon, 6), round(lat, 6)]
    return [_reproject_coords(c, transformer) for c in coords]


def _normalize_category(level_iii: Optional[str]) -> str:
    raw = (level_iii or "").strip().lower()
    if "reservoir" in raw or "barrage" in raw:
        return "reservoir"
    if "lake" in raw:
        return "lake"
    if "tank" in raw:
        return "tank"
    if "pond" in raw:
        return "pond"
    if "wetland" in raw or "marsh" in raw or "swamp" in raw:
        return "wetland"
    if "lagoon" in raw or "backwater" in raw:
        return "backwater"
    if "estuar" in raw or "creek" in raw:
        return "estuary"
    if "river" in raw or "stream" in raw:
        return "river_polygon"
    return raw.replace("/", "_").replace(" ", "_") if raw else "water_body"


def _validate_reproject(raw_geom: Dict[str, Any], transformer: Transformer) -> Tuple[Optional[Dict[str, Any]], Optional[float], Optional[float], bool, Optional[str]]:
    try:
        gtype = raw_geom.get("type")
        if gtype not in ("Polygon", "MultiPolygon"):
            return None, None, None, False, f"unsupported_type:{gtype}"
        reproj = {"type": gtype, "coordinates": _reproject_coords(raw_geom.get("coordinates", []), transformer)}
        geom = shape(reproj)
    except Exception as exc:
        return None, None, None, False, f"reproject_error:{exc}"
    if geom.is_empty:
        return None, None, None, False, "empty"
    repaired = False
    if not geom.is_valid:
        geom = geom.buffer(0)
        repaired = True
        if geom.is_empty or not geom.is_valid:
            return None, None, None, True, "invalid_after_repair"
    if not isinstance(geom, (Polygon, MultiPolygon)):
        return None, None, None, repaired, f"bad_type:{geom.geom_type}"
    minx, miny, maxx, maxy = geom.bounds
    if not (70.0 <= minx <= 85.0 and 70.0 <= maxx <= 85.0 and 6.0 <= miny <= 20.0 and 6.0 <= maxy <= 20.0):
        return None, None, None, repaired, f"out_of_bounds:{minx:.2f},{miny:.2f}"
    c = geom.centroid

    def _rnd(node):
        if not node:
            return node
        if isinstance(node[0], (int, float)):
            return [round(node[0], 6), round(node[1], 6)]
        return [_rnd(x) for x in node]

    mapped = mapping(geom)
    return {"type": mapped["type"], "coordinates": _rnd(mapped["coordinates"])}, round(float(c.y), 6), round(float(c.x), 6), repaired, None


def import_state_zip(zip_path: Path, dataset_key: str, state_name: str, id_prefix: str, batch_size: int = 1000) -> Dict[str, Any]:
    t0 = time.time()
    sha = _compute_sha256(zip_path)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    ensure_south_india_schema_and_registry(db)

    existing_fids: Set[str] = {
        r[0]
        for r in db.query(models.WaterBody.source_feature_id)
        .filter(models.WaterBody.source_dataset == dataset_key, models.WaterBody.source_feature_id.isnot(None))
        .all()
    }
    seen: Set[str] = set()
    transformer = Transformer.from_crs(SOURCE_CRS, TARGET_CRS, always_xy=True)

    source_count = valid = repaired = invalid = reproj_fail = dups = unnamed = imported = 0
    cats = Counter()
    now = datetime.now(timezone.utc)
    wb_batch: List[Dict[str, Any]] = []
    bnd_batch: List[Dict[str, Any]] = []

    def _flush():
        nonlocal imported
        if not wb_batch:
            return
        try:
            db.bulk_insert_mappings(models.WaterBody, wb_batch)
            db.bulk_insert_mappings(models.WaterBodyBoundary, bnd_batch)
            db.commit()
            imported += len(wb_batch)
        except Exception as exc:
            db.rollback()
            raise RuntimeError(f"Batch failed: {exc}") from exc
        finally:
            wb_batch.clear()
            bnd_batch.clear()

    with zipfile.ZipFile(zip_path, "r") as zf:
        entry = next(n for n in zf.namelist() if n.lower().endswith((".geojson", ".json")))
        with zf.open(entry, "r") as fh:
            for feat in ijson.items(fh, "features.item"):
                source_count += 1
                props = _json_clean(feat.get("properties") or {})
                fid = str(props.get("id") if props.get("id") is not None else props.get("objectid_1") or source_count)
                if fid in existing_fids or fid in seen:
                    dups += 1
                    continue
                seen.add(fid)
                raw_geom = feat.get("geometry")
                if not raw_geom:
                    invalid += 1
                    continue
                geom_dict, clat, clon, was_rep, err = _validate_reproject(raw_geom, transformer)
                if err:
                    if err.startswith("reproject_error") or err.startswith("out_of_bounds"):
                        reproj_fail += 1
                    else:
                        invalid += 1
                    continue
                valid += 1
                if was_rep:
                    repaired += 1
                wetname = str(props.get("wetname") or "").strip()
                if not wetname:
                    unnamed += 1
                lvl3 = str(props.get("level_iii") or "Water Body").strip()
                cat = _normalize_category(lvl3)
                cats[cat] += 1
                area_km2 = round(float(props.get("area_ha") or 0.0) / 100.0, 5)
                perim_km = round(float(props.get("shape_length") or 0.0) / 1000.0, 4)
                wb_id = f"{id_prefix}-{fid}"

                wb_batch.append({
                    "id": wb_id,
                    "name": (wetname if wetname else f"Unnamed {lvl3} ({id_prefix} #{fid})")[:255],
                    "district": "Unknown",
                    "state": state_name,
                    "basin": str(props.get("ds_name") or "Unassigned Basin")[:128],
                    "category": cat[:64],
                    "latitude": clat,
                    "longitude": clon,
                    "reference_area_km2": area_km2,
                    "data_source_type": "real",
                    "source_dataset": dataset_key,
                    "source_feature_id": fid,
                    "provenance_type": "official_source",
                    "verification_status": "source_mapped",
                    "original_crs": SOURCE_CRS,
                    "import_date": now,
                    "monitoring_status": "inventory_only",
                    "source_notes": f"Official NWIC {state_name} Surface Waterbodies (SHA-256: {sha[:16]}…). Reprojected {SOURCE_CRS}->{TARGET_CRS}. Repaired={was_rep}. District absent in source.",
                    "source_properties": props,
                    "created_at": now,
                    "updated_at": now,
                })
                bnd_batch.append({
                    "water_body_id": wb_id,
                    "version": 1,
                    "geojson": geom_dict,
                    "area_km2": area_km2,
                    "perimeter_km": perim_km,
                    "source": dataset_key,
                    "is_active": True,
                    "captured_at": now,
                })
                if len(wb_batch) >= batch_size:
                    _flush()

    _flush()

    total_for_ds = db.query(models.WaterBody).filter(models.WaterBody.source_dataset == dataset_key).count()
    reg = db.query(models.DatasetRegistry).filter(models.DatasetRegistry.dataset_key == dataset_key).first()
    if reg:
        reg.feature_count = total_for_ds
        reg.import_status = "imported"
        reg.download_date = now
        reg.crs = f"{SOURCE_CRS} -> {TARGET_CRS}"
        reg.known_limitations = (
            f"Imported {total_for_ds:,} official MultiPolygon features (SHA-256: {sha[:16]}…). "
            "District absent in source ('Unknown'). Historical satellite time series unavailable for inventory-only records."
        )
    db.add(
        models.AuditLog(
            actor="import_nwdp_state_cli",
            actor_role="system",
            action=f"IMPORT_{dataset_key.upper()}",
            entity_type="dataset",
            entity_id=dataset_key,
            details={"source_count": source_count, "imported": imported, "repaired": repaired, "duplicates": dups},
        )
    )
    db.commit()
    db.close()

    return {
        "dataset_key": dataset_key,
        "state": state_name,
        "sha256": sha,
        "source_count": source_count,
        "valid_count": valid,
        "repaired_count": repaired,
        "invalid_count": invalid,
        "reproject_fail_count": reproj_fail,
        "duplicate_count": dups,
        "unnamed_count": unnamed,
        "imported_count": imported,
        "top_categories": dict(cats.most_common(10)),
        "elapsed_seconds": round(time.time() - t0, 2),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--file", required=True)
    p.add_argument("--dataset", required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--prefix", required=True)
    p.add_argument("--batch-size", type=int, default=1000)
    args = p.parse_args()
    res = import_state_zip(Path(args.file), args.dataset, args.state, args.prefix, args.batch_size)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
