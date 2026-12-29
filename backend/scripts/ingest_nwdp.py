"""Reusable CLI to ingest official NWDP / India-WRIS GeoJSON or ZIP archives into ERIWATCH AI.

Usage (Windows PowerShell):
    cd backend
    .\\.venv\\Scripts\\python.exe scripts\\ingest_nwdp.py --file wb_tn_geojson.zip --dataset nwdp_wb_tn --state "Tamil Nadu"
"""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import Base, SessionLocal, engine
from app.intelligence.geo_ingestion import (
    ensure_south_india_schema_and_registry,
    ingest_water_bodies_geojson,
    load_geojson_from_path,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest official South India GeoJSON/ZIP water-body datasets.")
    parser.add_argument("--file", required=True, help="Path to .geojson, .json, or .zip archive")
    parser.add_argument("--dataset", required=True, help="Dataset registry key (e.g., nwdp_wb_tn, nwdp_wb_py, nwdp_wb_kl)")
    parser.add_argument("--state", required=True, help="Default state/UT name (Kerala, Tamil Nadu, Puducherry)")
    parser.add_argument("--crs", default="EPSG:4326", help="Source CRS metadata (default EPSG:4326)")
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        raise SystemExit(f"File not found: {path}")

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_south_india_schema_and_registry(db)
        fc = load_geojson_from_path(path)
        summary = ingest_water_bodies_geojson(
            db,
            fc,
            dataset_key=args.dataset,
            default_state=args.state,
            provenance_type="official_source",
            crs=args.crs,
        )
        print("Ingestion summary:", summary)
    finally:
        db.close()


if __name__ == "__main__":
    main()
