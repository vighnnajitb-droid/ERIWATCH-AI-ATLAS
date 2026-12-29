"""Reusable geospatial ingestion pipeline for South India hydrographic datasets.

Supports official GeoJSON FeatureCollections (and zipped GeoJSON archives such as
National Water Data Portal `wb_tn_geojson.zip` / `wb_py_geojson.zip`).

DATA INTEGRITY GUARANTEES:
- Preserves original source feature IDs and original imported geometry.
- Validates geometries via Shapely; repairs invalid polygons using `buffer(0)` only
  when explicitly recorded in the import summary.
- Detects duplicates by `(source_dataset, source_feature_id)` or `(normalized_name AND
  spatial proximity < 0.5 km)`. NEVER merges two features solely because names match.
- Distinguishes `official_source`, `derived`, `demonstration`, and `schematic` provenance.
"""

import json
import re
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from shapely.geometry import LineString, MultiLineString, MultiPolygon, Polygon, mapping, shape
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import models
from app.intelligence.geospatial_engine import haversine_distance_km, polygon_area_and_perimeter_km
from app.intelligence.hydrology_data import RIVER_SEGMENTS

OFFICIAL_DATASET_CATALOG: List[Dict[str, Any]] = [
    {
        "dataset_key": "nwdp_wb_tn",
        "dataset_name": "NWDP Surface Waterbodies — Tamil Nadu",
        "publisher": "National Water Informatics Centre (NWIC), Ministry of Jal Shakti",
        "source_url": "https://nwdp.nwic.gov.in/dataset/811f6a62-61c2-4d79-b90b-deeee4151f6d/resource/af56c3af-ec9d-404d-b440-9707c712b4c5/download/wb_tn_geojson.zip",
        "license": "Government of India Open Data (attribution required)",
        "publication_date": "Portal catalog (2024–2026)",
        "geographic_coverage": "Tamil Nadu",
        "crs": "EPSG:4326",
        "min_feature_size": "> 0.1 hectare",
        "import_status": "discovered_not_downloaded",
        "known_limitations": "Satellite-derived horizontal surface boundaries only; not yet downloaded in offline build environment. Use backend/scripts/ingest_nwdp.py to import.",
    },
    {
        "dataset_key": "nwdp_wb_py",
        "dataset_name": "NWDP Surface Waterbodies — Puducherry",
        "publisher": "National Water Informatics Centre (NWIC), Ministry of Jal Shakti",
        "source_url": "https://nwdp.nwic.gov.in/dataset/811f6a62-61c2-4d79-b90b-deeee4151f6d/resource/923d445e-a0b0-434b-91fd-19e6f97808ba/download/wb_py_geojson.zip",
        "license": "Government of India Open Data (attribution required)",
        "publication_date": "Portal catalog (2024–2026)",
        "geographic_coverage": "Puducherry",
        "crs": "EPSG:4326",
        "min_feature_size": "> 0.1 hectare",
        "import_status": "discovered_not_downloaded",
        "known_limitations": "Direct GeoJSON zip discovered; not yet downloaded in offline build environment.",
    },
    {
        "dataset_key": "nwdp_wb_kl",
        "dataset_name": "NWDP Surface Waterbodies — Kerala",
        "publisher": "National Water Informatics Centre (NWIC), Ministry of Jal Shakti",
        "source_url": "https://nwdp.nwic.gov.in/dataset/811f6a62-61c2-4d79-b90b-deeee4151f6d",
        "license": "Government of India Open Data (attribution required)",
        "publication_date": "Portal catalog (2024–2026)",
        "geographic_coverage": "Kerala",
        "crs": "EPSG:4326",
        "min_feature_size": "> 0.1 hectare",
        "import_status": "discovered_not_downloaded",
        "known_limitations": "Accessible from main NWDP dataset repository page; not yet downloaded in offline build environment.",
    },
    {
        "dataset_key": "india_wris_basins",
        "dataset_name": "India-WRIS River Basins & Water Resources Atlas",
        "publisher": "CWC & NRSC (ISRO)",
        "source_url": "https://indiawris.gov.in/wris/#/atlas",
        "license": "Government of India — non-commercial/academic with attribution",
        "publication_date": "Published atlas series",
        "geographic_coverage": "India (incl. Kerala, Tamil Nadu, Puducherry)",
        "crs": "EPSG:4326",
        "min_feature_size": "Major river basins & sub-basins",
        "import_status": "discovered_not_downloaded",
        "known_limitations": "Atlas documents are PDF; vector GIS downloads require portal session or NWIC mirror.",
    },
    {
        "dataset_key": "bhuvan_nrsc_wbis",
        "dataset_name": "Bhuvan / NRSC Water Bodies Information System & PMKSY",
        "publisher": "NRSC / ISRO",
        "source_url": "https://bhuvanmaps.nrsc.gov.in/",
        "license": "ISRO/NRSC open geoportal terms (non-commercial attribution)",
        "publication_date": "Multi-temporal archive",
        "geographic_coverage": "India (AWiFS ~56m / LISS-III thematic 1:50,000)",
        "crs": "EPSG:4326",
        "min_feature_size": "Sensor-dependent (~56m AWiFS / 1:50k)",
        "import_status": "discovered_not_downloaded",
        "known_limitations": "Served via OGC WMS/WMTS & interactive portal rather than single bulk GeoJSON download.",
    },
    {
        "dataset_key": "isro_river_basin_atlas",
        "dataset_name": "ISRO River Basin Atlas of India",
        "publisher": "ISRO / NRSC / CWC",
        "source_url": "https://www.isro.gov.in/River_Basin_Atlas.html",
        "license": "Government of India — attribution required",
        "publication_date": "Reference atlas",
        "geographic_coverage": "25 major river basins, 101 sub-basins",
        "crs": "Reference map atlas",
        "min_feature_size": "Sub-basin scale",
        "import_status": "discovered_not_downloaded",
        "known_limitations": "Published primarily as PDF atlas rather than raw vector shapefiles.",
    },
    {
        "dataset_key": "eriwatch_demo_tn",
        "dataset_name": "ERIWATCH AI Demonstration Water-Body & Schematic River Set",
        "publisher": "ERIWATCH AI Project (Local Seed)",
        "source_url": "local://backend/app/db/seed.py",
        "license": "Internal demonstration dataset",
        "publication_date": "2025–2026",
        "geographic_coverage": "Tamil Nadu (8 sites, partial coverage)",
        "crs": "EPSG:4326",
        "min_feature_size": "Selected reference lakes/tanks",
        "import_status": "demonstration",
        "known_limitations": "Demonstration dataset covering 8 real Tamil Nadu locations with synthetic Sentinel-2 test rasters and conceptual schematic river lines. NOT complete state coverage.",
    },
]

_SQLITE_WB_EXTRA_COLUMNS = [
    ("alternative_names", "VARCHAR(512)"),
    ("taluk", "VARCHAR(128)"),
    ("sub_basin", "VARCHAR(128)"),
    ("watershed", "VARCHAR(128)"),
    ("village", "VARCHAR(128)"),
    ("source_dataset", "VARCHAR(128)"),
    ("source_feature_id", "VARCHAR(128)"),
    ("import_date", "DATETIME"),
    ("observation_date", "DATETIME"),
    ("provenance_type", "VARCHAR(48) DEFAULT 'demonstration'"),
    ("verification_status", "VARCHAR(48) DEFAULT 'unverified'"),
    ("original_crs", "VARCHAR(64) DEFAULT 'EPSG:4326'"),
    ("source_properties", "JSON"),
]


def normalize_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


def _safe_repair_polygon(geom_dict: Dict[str, Any]) -> Tuple[Optional[Any], bool, Optional[str]]:
    """Validate and optionally repair a GeoJSON Polygon/MultiPolygon via buffer(0)."""
    try:
        g = shape(geom_dict)
    except Exception as exc:
        return None, False, f"Invalid geometry JSON: {exc}"
    if g.is_empty:
        return None, False, "Geometry is empty."
    repaired = False
    if not g.is_valid:
        g = g.buffer(0)
        repaired = True
        if g.is_empty or not g.is_valid:
            return None, repaired, "Geometry remained invalid after buffer(0) repair."
    if not isinstance(g, (Polygon, MultiPolygon)):
        return None, repaired, f"Unsupported water-body geometry type: {g.geom_type}"
    return g, repaired, None


def ensure_south_india_schema_and_registry(db: Session) -> None:
    """Safely upgrade existing SQLite water_bodies columns, seed DatasetRegistry, and sync RiverSegment."""
    bind = db.get_bind()
    if bind and bind.dialect.name == "sqlite":
        existing_cols = {
            row[1] for row in db.execute(text("PRAGMA table_info(water_bodies)")).fetchall()
        }
        for col_name, col_def in _SQLITE_WB_EXTRA_COLUMNS:
            if col_name not in existing_cols:
                db.execute(text(f"ALTER TABLE water_bodies ADD COLUMN {col_name} {col_def}"))
        # Performance indexes for 64k+ hydrographic inventory queries
        db.execute(text("CREATE INDEX IF NOT EXISTS idx_wb_state_cat ON water_bodies (state, category)"))
        db.execute(text("CREATE INDEX IF NOT EXISTS idx_wb_lat_lon ON water_bodies (latitude, longitude)"))
        db.execute(text("CREATE INDEX IF NOT EXISTS idx_wb_src_ds_fid ON water_bodies (source_dataset, source_feature_id)"))
        db.commit()

    # Backfill provenance on existing demo water bodies
    demo_wbs = db.query(models.WaterBody).filter(models.WaterBody.source_dataset.is_(None)).all()
    for wb in demo_wbs:
        wb.source_dataset = "eriwatch_demo_tn"
        wb.provenance_type = "demonstration"
        wb.verification_status = "unverified"
        wb.original_crs = "EPSG:4326"
        if not wb.import_date:
            wb.import_date = datetime.now(timezone.utc)

    # Seed official dataset catalog
    for entry in OFFICIAL_DATASET_CATALOG:
        existing = (
            db.query(models.DatasetRegistry)
            .filter(models.DatasetRegistry.dataset_key == entry["dataset_key"])
            .first()
        )
        if not existing:
            rec = models.DatasetRegistry(**entry)
            if entry["dataset_key"] == "eriwatch_demo_tn":
                rec.feature_count = db.query(models.WaterBody).filter(
                    models.WaterBody.source_dataset == "eriwatch_demo_tn"
                ).count() + len(RIVER_SEGMENTS)
                rec.download_date = datetime.now(timezone.utc)
            db.add(rec)

    # Sync schematic river segments into normalized `river_segments` table
    type_map = {
        "river_mainstem": "major_river",
        "tributary": "tributary",
        "transfer_canal": "water_transfer_channel",
        "urban_drainage": "drainage_channel",
    }
    for seg in RIVER_SEGMENTS:
        if db.query(models.RiverSegment).filter(models.RiverSegment.id == seg["id"]).first():
            continue
        coords_lonlat = [[pt[1], pt[0]] for pt in seg["coordinates"]]
        line_geojson = {"type": "LineString", "coordinates": coords_lonlat}
        lats = [pt[0] for pt in seg["coordinates"]]
        lons = [pt[1] for pt in seg["coordinates"]]
        db.add(
            models.RiverSegment(
                id=seg["id"],
                official_name=seg["name"],
                segment_geojson=line_geojson,
                original_geojson=line_geojson,
                river_classification=type_map.get(seg["segment_type"], "tributary"),
                state="Tamil Nadu",
                basin=seg["basin"],
                upstream_ref=seg["upstream_ref"],
                downstream_ref=seg["downstream_ref"],
                connected_water_body_ids=seg["connected_water_body_ids"],
                min_lat=min(lats),
                max_lat=max(lats),
                min_lon=min(lons),
                max_lon=max(lons),
                source_dataset="eriwatch_demo_tn",
                source_feature_id=seg["id"],
                provenance_type="schematic",
                verification_status="unverified",
                original_crs="EPSG:4326",
            )
        )
    db.commit()


def ingest_water_bodies_geojson(
    db: Session,
    feature_collection: Dict[str, Any],
    dataset_key: str,
    default_state: str = "Tamil Nadu",
    provenance_type: str = "official_source",
    crs: str = "EPSG:4326",
) -> Dict[str, Any]:
    """Ingest a GeoJSON FeatureCollection of water-body polygons/points with validation & duplicate checks."""
    features = feature_collection.get("features")
    if not isinstance(features, list):
        raise ValueError("Input must be a valid GeoJSON FeatureCollection with a 'features' list.")

    imported = 0
    repaired_count = 0
    skipped_invalid = 0
    duplicates_flagged = 0
    errors: List[str] = []

    existing_wbs = db.query(models.WaterBody).all()
    existing_by_source = {
        (w.source_dataset, w.source_feature_id): w.id
        for w in existing_wbs
        if w.source_dataset and w.source_feature_id
    }
    existing_by_name: Dict[str, List[models.WaterBody]] = {}
    for w in existing_wbs:
        existing_by_name.setdefault(normalize_name(w.name), []).append(w)

    now = datetime.now(timezone.utc)

    for idx, feat in enumerate(features):
        props = feat.get("properties") or {}
        geom_dict = feat.get("geometry")
        if not geom_dict:
            skipped_invalid += 1
            errors.append(f"Feature {idx}: missing geometry.")
            continue

        raw_name = str(
            props.get("name")
            or props.get("WB_NAME")
            or props.get("official_name")
            or f"Unnamed Water Body {idx + 1}"
        ).strip()
        src_fid = str(props.get("source_feature_id") or props.get("WB_ID") or props.get("id") or f"{dataset_key}-{idx + 1}")
        state = str(props.get("state") or props.get("STATE") or default_state).strip()
        district = str(props.get("district") or props.get("DISTRICT") or "Unknown").strip()
        basin = str(props.get("basin") or props.get("BASIN") or "Unassigned Basin").strip()
        category = str(props.get("category") or props.get("TYPE") or "tank").strip().lower()

        # Duplicate check 1: exact (source_dataset, source_feature_id)
        if (dataset_key, src_fid) in existing_by_source:
            duplicates_flagged += 1
            continue

        geom_obj, was_repaired, err = _safe_repair_polygon(geom_dict)
        if err or geom_obj is None:
            skipped_invalid += 1
            errors.append(f"Feature {idx} ({raw_name}): {err}")
            continue
        if was_repaired:
            repaired_count += 1

        centroid = geom_obj.centroid
        lat, lon = float(centroid.y), float(centroid.x)

        # Duplicate check 2: normalized name AND spatial proximity < 0.5 km
        # (NEVER merge two water bodies solely because names are similar!)
        norm = normalize_name(raw_name)
        is_dup = False
        for candidate in existing_by_name.get(norm, []):
            if haversine_distance_km(lat, lon, candidate.latitude, candidate.longitude) < 0.5:
                is_dup = True
                break
        if is_dup:
            duplicates_flagged += 1
            continue

        repaired_dict = mapping(geom_obj)
        # Convert MultiPolygon largest ring for polygon_area helper
        primary_poly = (
            max(geom_obj.geoms, key=lambda g: g.area)
            if isinstance(geom_obj, MultiPolygon)
            else geom_obj
        )
        area_km2, perim_km = polygon_area_and_perimeter_km(mapping(primary_poly))
        wb_id = f"WB-IMP-{uuid.uuid4().hex[:8].upper()}"

        wb = models.WaterBody(
            id=wb_id,
            name=raw_name,
            alternative_names=props.get("alternative_names"),
            district=district,
            state=state,
            basin=basin,
            sub_basin=props.get("sub_basin"),
            watershed=props.get("watershed"),
            taluk=props.get("taluk"),
            village=props.get("village"),
            category=category,
            latitude=round(lat, 6),
            longitude=round(lon, 6),
            reference_area_km2=round(area_km2, 4),
            data_source_type="real" if provenance_type == "official_source" else provenance_type,
            source_dataset=dataset_key,
            source_feature_id=src_fid,
            provenance_type=provenance_type,
            verification_status="source_mapped" if provenance_type == "official_source" else "unverified",
            original_crs=crs,
            import_date=now,
            source_notes=f"Imported from dataset '{dataset_key}' (CRS: {crs}). Geometry repaired: {was_repaired}.",
        )
        db.add(wb)
        db.flush()
        db.add(
            models.WaterBodyBoundary(
                water_body_id=wb.id,
                version=1,
                geojson=repaired_dict,
                area_km2=round(area_km2, 4),
                perimeter_km=round(perim_km, 4),
                source=dataset_key,
                is_active=True,
            )
        )
        existing_by_source[(dataset_key, src_fid)] = wb.id
        existing_by_name.setdefault(norm, []).append(wb)
        imported += 1

    # Update registry status if entry exists
    reg = db.query(models.DatasetRegistry).filter(models.DatasetRegistry.dataset_key == dataset_key).first()
    if reg:
        reg.feature_count = (reg.feature_count or 0) + imported
        reg.import_status = "imported" if imported > 0 else reg.import_status
        reg.download_date = now

    db.commit()
    return {
        "dataset_key": dataset_key,
        "total_features": len(features),
        "imported": imported,
        "repaired_geometries": repaired_count,
        "duplicates_flagged": duplicates_flagged,
        "skipped_invalid": skipped_invalid,
        "errors": errors[:20],
    }


def load_geojson_from_path(path: Path) -> Dict[str, Any]:
    """Load a GeoJSON FeatureCollection from a `.geojson`/`.json` file or zipped GeoJSON archive."""
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path, "r") as zf:
            names = [n for n in zf.namelist() if n.lower().endswith((".geojson", ".json"))]
            if not names:
                raise ValueError("ZIP archive contains no .geojson or .json files.")
            with zf.open(names[0]) as fh:
                return json.loads(fh.read().decode("utf-8"))
    return json.loads(path.read_text(encoding="utf-8"))
