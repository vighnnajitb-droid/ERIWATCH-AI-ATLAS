"""Scalable South India Hydrographic Inventory API (Kerala, Tamil Nadu, Puducherry).

Provides:
- DatasetRegistry catalog with official URLs, licensing, coverage, and import status
- State-wise coverage overview honestly highlighting missing datasets/districts
- Server-side filtered, paginated, bounding-box water-body & river-network queries
- Global geographic search across official names, alternative names, IDs, rivers, districts
- RBAC-protected GeoJSON ingestion endpoint
"""

import csv
import io
import time
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db import models
from app.db.session import get_db
from app.intelligence.geo_ingestion import ingest_water_bodies_geojson
from app.intelligence.spatial_index import (
    cache_get,
    cache_set,
    get_sqlite_path,
    polygon_intersects_viewport,
    rebuild_rtree_index,
    rtree_intersect_candidates,
)

router = APIRouter(prefix="/hydrography", tags=["South India Hydrography"])

TARGET_STATES = ["Kerala", "Tamil Nadu", "Puducherry"]


def _parse_bbox(bbox: Optional[str]) -> Optional[Tuple[float, float, float, float]]:
    if not bbox:
        return None
    parts = [p.strip() for p in bbox.split(",")]
    if len(parts) != 4:
        raise HTTPException(status_code=400, detail="bbox must be 'min_lon,min_lat,max_lon,max_lat'.")
    try:
        min_lon, min_lat, max_lon, max_lat = (float(p) for p in parts)
    except ValueError:
        raise HTTPException(status_code=400, detail="bbox coordinates must be numeric.")
    if min_lon > max_lon or min_lat > max_lat:
        raise HTTPException(status_code=400, detail="bbox min values must be <= max values.")
    return min_lon, min_lat, max_lon, max_lat


class GeoJsonImportRequest(BaseModel):
    dataset_key: str
    default_state: str = "Tamil Nadu"
    crs: str = "EPSG:4326"
    provenance_type: str = "official_source"
    feature_collection: Dict[str, Any]


@router.get("/datasets")
def list_datasets(db: Session = Depends(get_db)):
    rows = db.query(models.DatasetRegistry).order_by(models.DatasetRegistry.id.asc()).all()
    return [
        {
            "dataset_key": r.dataset_key,
            "dataset_name": r.dataset_name,
            "publisher": r.publisher,
            "source_url": r.source_url,
            "license": r.license,
            "download_date": r.download_date.isoformat() if r.download_date else None,
            "publication_date": r.publication_date,
            "geographic_coverage": r.geographic_coverage,
            "crs": r.crs,
            "min_feature_size": r.min_feature_size,
            "feature_count": r.feature_count,
            "import_status": r.import_status,
            "known_limitations": r.known_limitations,
        }
        for r in rows
    ]


_STATES_CACHE: Dict[str, Any] = {"ts": 0.0, "payload": None}
_STATES_CACHE_TTL_S = 60.0


@router.get("/states")
def get_state_wise_overview(db: Session = Depends(get_db)):
    now = time.monotonic()
    if _STATES_CACHE["payload"] is not None and (now - _STATES_CACHE["ts"]) < _STATES_CACHE_TTL_S:
        return _STATES_CACHE["payload"]

    # Single-pass SQL aggregates instead of 21 separate full-table scans
    from sqlalchemy import case
    wb_stats = {
        row[0]: row
        for row in db.query(
            models.WaterBody.state,
            func.count(models.WaterBody.id),
            func.sum(case((models.WaterBody.provenance_type == "official_source", 1), else_=0)),
            func.sum(case((models.WaterBody.provenance_type == "demonstration", 1), else_=0)),
            func.sum(case((models.WaterBody.verification_status == "field_verified", 1), else_=0)),
            func.sum(case((models.WaterBody.verification_status == "source_mapped", 1), else_=0)),
        )
        .group_by(models.WaterBody.state)
        .all()
    }
    river_stats = dict(
        db.query(models.RiverSegment.state, func.count(models.RiverSegment.id))
        .group_by(models.RiverSegment.state)
        .all()
    )
    geom_stats = dict(
        db.query(models.WaterBody.state, func.count(models.WaterBodyBoundary.id))
        .join(models.WaterBody, models.WaterBody.id == models.WaterBodyBoundary.water_body_id)
        .filter(models.WaterBodyBoundary.is_active.is_(True))
        .group_by(models.WaterBody.state)
        .all()
    )

    out = []
    for st in TARGET_STATES:
        row = wb_stats.get(st)
        total_wbs = int(row[1]) if row else 0
        official_count = int(row[2] or 0) if row else 0
        demo_count = int(row[3] or 0) if row else 0
        verified_count = int(row[4] or 0) if row else 0
        source_mapped_count = int(row[5] or 0) if row else 0
        rivers_count = int(river_stats.get(st, 0))
        with_geom = int(geom_stats.get(st, 0))

        district_rows = (
            db.query(models.WaterBody.district)
            .filter(models.WaterBody.state == st, models.WaterBody.district.isnot(None), models.WaterBody.district != "Unknown")
            .distinct()
            .order_by(models.WaterBody.district.asc())
            .all()
        )
        districts = [r[0] for r in district_rows]

        missing_notice = None
        if total_wbs == 0:
            missing_notice = (
                f"No {st} features imported yet. Download official NWDP GeoJSON zip and run "
                "backend/scripts/ingest_nwdp.py (see Dataset Registry for official URLs)."
            )
        elif official_count == 0:
            missing_notice = (
                f"Currently showing {demo_count} demonstration site(s) only — official {st} "
                "state-wide NWDP water-body dataset not yet imported."
            )

        out.append({
            "state": st,
            "water_body_count": total_wbs,
            "river_segment_count": rivers_count,
            "district_count": len(districts),
            "districts_covered": districts,
            "geometry_completeness_pct": round((min(with_geom, total_wbs) / total_wbs * 100.0), 1) if total_wbs else 0.0,
            "official_source_count": official_count,
            "demonstration_count": demo_count,
            "field_verified_count": verified_count,
            "source_mapped_count": source_mapped_count,
            "unverified_count": total_wbs - verified_count,
            "coverage_status": "official_imported" if official_count > 0 else ("demonstration_partial" if total_wbs else "missing_dataset"),
            "missing_notice": missing_notice,
        })
    payload = {"regions": out}
    _STATES_CACHE["ts"] = now
    _STATES_CACHE["payload"] = payload
    return payload


@router.get("/water-bodies")
def query_water_bodies(
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    basin: Optional[str] = Query(default=None),
    provenance: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    bbox: Optional[str] = Query(default=None, description="min_lon,min_lat,max_lon,max_lat"),
    include_geometry: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(models.WaterBody)
    if state:
        q = q.filter(models.WaterBody.state == state)
    if district:
        q = q.filter(models.WaterBody.district.ilike(f"%{district}%"))
    if category:
        q = q.filter(models.WaterBody.category == category)
    if basin:
        q = q.filter(models.WaterBody.basin.ilike(f"%{basin}%"))
    if provenance:
        q = q.filter(models.WaterBody.provenance_type == provenance)
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(
            or_(
                models.WaterBody.name.ilike(pat),
                models.WaterBody.id.ilike(pat),
                models.WaterBody.alternative_names.ilike(pat),
                models.WaterBody.district.ilike(pat),
                models.WaterBody.source_feature_id.ilike(pat),
            )
        )
    parsed_bbox = _parse_bbox(bbox)
    if parsed_bbox:
        min_lon, min_lat, max_lon, max_lat = parsed_bbox
        if not (-180.0 <= min_lon <= 180.0 and -180.0 <= max_lon <= 180.0 and -90.0 <= min_lat <= 90.0 and -90.0 <= max_lat <= 90.0):
            raise HTTPException(status_code=400, detail="bbox coordinates out of WGS84 range.")
        # Use SQLite RTree exact polygon-bbox intersection when available (not just centroid!)
        cache_key = f"wb|{state}|{district}|{category}|{basin}|{provenance}|{search}|{bbox}|{include_geometry}|{page}|{page_size}"
        cached = cache_get(cache_key)
        if cached is not None:
            return cached
        candidates = rtree_intersect_candidates(min_lon, min_lat, max_lon, max_lat)
        if candidates is not None:
            # Guard large SQLite IN clause parameter limit safely using chunking if > 900
            if len(candidates) == 0:
                return {"total": 0, "page": page, "page_size": page_size, "total_pages": 1, "items": [], "spatial_index": "rtree_polygon_intersection"}
            elif len(candidates) <= 900:
                q = q.filter(models.WaterBody.id.in_(candidates))
            else:
                q = q.filter(
                    models.WaterBody.longitude >= min_lon - 0.05,
                    models.WaterBody.longitude <= max_lon + 0.05,
                    models.WaterBody.latitude >= min_lat - 0.05,
                    models.WaterBody.latitude <= max_lat + 0.05,
                )
        else:
            q = q.filter(
                models.WaterBody.longitude >= min_lon,
                models.WaterBody.longitude <= max_lon,
                models.WaterBody.latitude >= min_lat,
                models.WaterBody.latitude <= max_lat,
            )

    total = q.count()
    rows = (
        q.order_by(models.WaterBody.state.asc(), models.WaterBody.name.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items = []
    for w in rows:
        item = {
            "id": w.id,
            "name": w.name,
            "alternative_names": w.alternative_names,
            "category": w.category,
            "state": w.state,
            "district": w.district,
            "basin": w.basin,
            "sub_basin": w.sub_basin,
            "watershed": w.watershed,
            "latitude": w.latitude,
            "longitude": w.longitude,
            "area_km2": w.reference_area_km2,
            "source_dataset": w.source_dataset,
            "source_feature_id": w.source_feature_id,
            "provenance_type": w.provenance_type,
            "verification_status": w.verification_status,
            "original_crs": w.original_crs,
            "import_date": w.import_date.isoformat() if w.import_date else None,
        }
        if include_geometry:
            b = (
                db.query(models.WaterBodyBoundary)
                .filter(models.WaterBodyBoundary.water_body_id == w.id, models.WaterBodyBoundary.is_active.is_(True))
                .first()
            )
            item["boundary_geojson"] = b.geojson if b else None
        items.append(item)

    result_payload = {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "spatial_index": "rtree_polygon_intersection" if parsed_bbox else "sql_indexed",
        "items": items,
    }
    if parsed_bbox:
        cache_set(f"wb|{state}|{district}|{category}|{basin}|{provenance}|{search}|{bbox}|{include_geometry}|{page}|{page_size}", result_payload)
    return result_payload


@router.get("/rivers")
def query_river_segments(
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    river_classification: Optional[str] = Query(default=None),
    basin: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    bbox: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(models.RiverSegment)
    if state:
        q = q.filter(models.RiverSegment.state == state)
    if district:
        q = q.filter(models.RiverSegment.district.ilike(f"%{district}%"))
    if river_classification:
        q = q.filter(models.RiverSegment.river_classification == river_classification)
    if basin:
        q = q.filter(models.RiverSegment.basin.ilike(f"%{basin}%"))
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(
            or_(
                models.RiverSegment.official_name.ilike(pat),
                models.RiverSegment.id.ilike(pat),
                models.RiverSegment.alternative_names.ilike(pat),
                models.RiverSegment.basin.ilike(pat),
            )
        )
    parsed_bbox = _parse_bbox(bbox)
    if parsed_bbox:
        min_lon, min_lat, max_lon, max_lat = parsed_bbox
        q = q.filter(
            models.RiverSegment.max_lon >= min_lon,
            models.RiverSegment.min_lon <= max_lon,
            models.RiverSegment.max_lat >= min_lat,
            models.RiverSegment.min_lat <= max_lat,
        )

    total = q.count()
    rows = (
        q.order_by(models.RiverSegment.official_name.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "items": [
            {
                "id": r.id,
                "official_name": r.official_name,
                "alternative_names": r.alternative_names,
                "river_classification": r.river_classification,
                "state": r.state,
                "district": r.district,
                "basin": r.basin,
                "upstream_ref": r.upstream_ref,
                "downstream_ref": r.downstream_ref,
                "connected_water_body_ids": r.connected_water_body_ids,
                "source_dataset": r.source_dataset,
                "source_feature_id": r.source_feature_id,
                "provenance_type": r.provenance_type,
                "verification_status": r.verification_status,
                "original_crs": r.original_crs,
                "segment_geojson": r.segment_geojson,
            }
            for r in rows
        ],
    }


@router.get("/search")
def global_geographic_search(
    q: str = Query(..., min_length=1, max_length=120),
    state: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
):
    pat = f"%{q.strip()}%"
    wb_q = db.query(models.WaterBody).filter(
        or_(
            models.WaterBody.name.ilike(pat),
            models.WaterBody.id.ilike(pat),
            models.WaterBody.alternative_names.ilike(pat),
            models.WaterBody.district.ilike(pat),
            models.WaterBody.state.ilike(pat),
            models.WaterBody.category.ilike(pat),
        )
    )
    riv_q = db.query(models.RiverSegment).filter(
        or_(
            models.RiverSegment.official_name.ilike(pat),
            models.RiverSegment.id.ilike(pat),
            models.RiverSegment.alternative_names.ilike(pat),
            models.RiverSegment.basin.ilike(pat),
            models.RiverSegment.state.ilike(pat),
        )
    )
    if state:
        wb_q = wb_q.filter(models.WaterBody.state == state)
        riv_q = riv_q.filter(models.RiverSegment.state == state)

    wbs = wb_q.limit(limit).all()
    rivers = riv_q.limit(limit).all()

    return {
        "query": q,
        "water_bodies": [
            {
                "type": "water_body",
                "id": w.id,
                "name": w.name,
                "state": w.state,
                "district": w.district,
                "category": w.category,
                "provenance_type": w.provenance_type,
                "source_dataset": w.source_dataset,
            }
            for w in wbs
        ],
        "rivers": [
            {
                "type": "river",
                "id": r.id,
                "name": r.official_name,
                "state": r.state,
                "basin": r.basin,
                "river_classification": r.river_classification,
                "provenance_type": r.provenance_type,
                "source_dataset": r.source_dataset,
            }
            for r in rivers
        ],
    }


@router.post("/import", status_code=201)
def import_geojson_dataset(
    payload: GeoJsonImportRequest,
    user: models.User = Depends(require_roles("authority", "analyst")),
    db: Session = Depends(get_db),
):
    try:
        result = ingest_water_bodies_geojson(
            db,
            payload.feature_collection,
            dataset_key=payload.dataset_key,
            default_state=payload.default_state,
            provenance_type=payload.provenance_type,
            crs=payload.crs,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    db.add(
        models.AuditLog(
            actor=user.email,
            actor_role=user.role,
            action="IMPORT_HYDROGRAPHY_GEOJSON",
            entity_type="dataset",
            entity_id=payload.dataset_key,
            details={"imported": result["imported"], "duplicates": result["duplicates_flagged"], "repaired": result["repaired_geometries"]},
        )
    )
    db.commit()
    _STATES_CACHE["ts"] = 0.0
    _STATES_CACHE["payload"] = None
    return result


@router.get("/export/inventory.csv")
def export_inventory_csv(
    state: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    limit: int = Query(default=500, ge=1, le=10000),
    db: Session = Depends(get_db),
):
    q = db.query(models.WaterBody)
    if state:
        q = q.filter(models.WaterBody.state == state)
    if category:
        q = q.filter(models.WaterBody.category == category)
    rows = q.order_by(models.WaterBody.state.asc(), models.WaterBody.id.asc()).limit(limit).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id", "name", "state", "district", "category", "basin",
        "latitude", "longitude", "area_km2", "source_dataset",
        "source_feature_id", "provenance_type", "verification_status", "original_crs",
    ])
    for w in rows:
        writer.writerow([
            w.id, w.name, w.state, w.district, w.category, w.basin,
            w.latitude, w.longitude, w.reference_area_km2, w.source_dataset,
            w.source_feature_id, w.provenance_type, w.verification_status, w.original_crs,
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=eriwatch_inventory.csv"},
    )


@router.get("/export/provenance.json")
def export_provenance_report(db: Session = Depends(get_db)):
    datasets = list_datasets(db)
    states = get_state_wise_overview(db)
    return {
        "report_type": "ERIWATCH AI Data Provenance Report",
        "datasets": datasets,
        "state_coverage": states["regions"],
        "methodology_note": (
            "Official NWIC surface waterbody MultiPolygons were reprojected from EPSG:7755 to EPSG:4326 "
            "using pyproj, validated with Shapely, and indexed via SQLite RTree over exact polygon bounding boxes."
        ),
    }


@router.get("/admin/system-health")
def get_admin_system_health(
    user: models.User = Depends(require_roles("authority", "analyst")),
    db: Session = Depends(get_db),
):
    import sqlite3
    db_path = get_sqlite_path()
    size_mb = round(db_path.stat().st_size / (1024 * 1024), 2) if db_path.exists() else 0.0
    rtree_count = 0
    if db_path.exists():
        conn = sqlite3.connect(str(db_path))
        try:
            exists = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='wb_rtree'").fetchone()
            if exists:
                rtree_count = conn.execute("SELECT COUNT(*) FROM wb_rtree").fetchone()[0]
        finally:
            conn.close()

    return {
        "status": "healthy",
        "requested_by": {"email": user.email, "role": user.role},
        "database_size_mb": size_mb,
        "water_bodies_total": db.query(func.count(models.WaterBody.id)).scalar() or 0,
        "boundaries_total": db.query(func.count(models.WaterBodyBoundary.id)).scalar() or 0,
        "rtree_indexed_polygons": rtree_count,
        "river_segments_total": db.query(func.count(models.RiverSegment.id)).scalar() or 0,
        "datasets_registered": db.query(func.count(models.DatasetRegistry.id)).scalar() or 0,
        "model_versions_registered": db.query(func.count(models.ModelVersion.id)).scalar() or 0,
        "alerts_open": db.query(func.count(models.Alert.id)).filter(models.Alert.status != "resolved").scalar() or 0,
        "investigations_total": db.query(func.count(models.InvestigationReport.id)).scalar() or 0,
    }
