"""Safe, batched migration script: local SQLite (74,259 verified records) -> PostgreSQL + PostGIS.

Does NOT modify the source SQLite database or re-import NWIC ZIP archives.

Usage (Windows PowerShell):
    cd backend
    $env:TARGET_DATABASE_URL="postgresql+psycopg2://user:pass@host:5432/dbname"
    .\\.venv\\Scripts\\python.exe scripts\\migrate_sqlite_to_postgis.py --dry-run
    .\\.venv\\Scripts\\python.exe scripts\\migrate_sqlite_to_postgis.py --batch-size 1000
"""

import argparse
import os
import sys
import time
from pathlib import Path
from typing import List, Type

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import models
from app.db.session import Base

TABLES_IN_ORDER: List[Type] = [
    models.User,
    models.ModelVersion,
    models.DatasetRegistry,
    models.WaterBody,
    models.WaterBodyBoundary,
    models.RiverSegment,
    models.SatelliteScene,
    models.WaterSpreadObservation,
    models.RainfallObservation,
    models.ChangeDetectionResult,
    models.AnomalyResult,
    models.ForecastResult,
    models.DigitalTwinSnapshot,
    models.WaterHealthAssessment,
    models.CommunityReport,
    models.InvestigationReport,
    models.EvidenceRecord,
    models.Alert,
    models.InspectionAssignment,
    models.InspectionRecord,
    models.AuditLog,
]


def _normalize_pg_url(url: str) -> str:
    url = url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://"):]
    if url.startswith("postgresql://") and "+psycopg2" not in url:
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def migrate(source_sqlite: Path, target_url: str, batch_size: int = 1000, dry_run: bool = False) -> None:
    if not source_sqlite.exists():
        raise FileNotFoundError(f"Source SQLite DB not found: {source_sqlite}")

    src_engine = create_engine(f"sqlite:///{source_sqlite.as_posix()}", future=True)
    SrcSession = sessionmaker(bind=src_engine, future=True)
    src_db = SrcSession()

    print("=== SOURCE SQLITE READ-ONLY AUDIT ===")
    src_counts = {}
    for model in TABLES_IN_ORDER:
        cnt = src_db.execute(select(func.count()).select_from(model)).scalar() or 0
        src_counts[model.__tablename__] = cnt
        print(f"  {model.__tablename__:28s}: {cnt:,}")

    if dry_run:
        print("\n[DRY-RUN] No writes performed. Remove --dry-run with TARGET_DATABASE_URL set to execute migration.")
        src_db.close()
        return

    pg_url = _normalize_pg_url(target_url)
    if pg_url.startswith("sqlite"):
        raise ValueError("TARGET_DATABASE_URL must point to PostgreSQL/PostGIS, not SQLite.")

    dst_engine = create_engine(pg_url, future=True)
    with dst_engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    Base.metadata.create_all(bind=dst_engine)
    DstSession = sessionmaker(bind=dst_engine, future=True)
    dst_db = DstSession()

    print("\n=== MIGRATING TO POSTGRESQL + POSTGIS ===")
    t0 = time.time()
    for model in TABLES_IN_ORDER:
        tbl = model.__tablename__
        total = src_counts[tbl]
        if total == 0:
            continue
        existing = dst_db.execute(select(func.count()).select_from(model)).scalar() or 0
        if existing >= total:
            print(f"  [SKIP] {tbl:28s}: already has {existing:,}/{total:,} rows")
            continue

        cols = [c.name for c in model.__table__.columns]
        offset = 0
        copied = 0
        while offset < total:
            rows = src_db.execute(select(model).offset(offset).limit(batch_size)).scalars().all()
            if not rows:
                break
            mappings = [{col: getattr(r, col) for col in cols} for r in rows]
            try:
                dst_db.bulk_insert_mappings(model, mappings)
                dst_db.commit()
                copied += len(mappings)
            except Exception as exc:
                dst_db.rollback()
                raise RuntimeError(f"Failed migrating {tbl} at offset {offset}: {exc}") from exc
            offset += batch_size
        print(f"  [OK]   {tbl:28s}: copied {copied:,} rows")

    print(f"\n=== RECONCILIATION ({time.time()-t0:.1f}s) ===")
    mismatches = 0
    for model in TABLES_IN_ORDER:
        tbl = model.__tablename__
        dst_cnt = dst_db.execute(select(func.count()).select_from(model)).scalar() or 0
        ok = dst_cnt == src_counts[tbl]
        if not ok:
            mismatches += 1
        print(f"  {tbl:28s}: src={src_counts[tbl]:,} | dst={dst_cnt:,} | {'MATCH' if ok else 'MISMATCH'}")

    src_db.close()
    dst_db.close()
    if mismatches:
        raise SystemExit(f"Migration finished with {mismatches} count mismatch(es)!")
    print("\nMigration completed with 100% row-count reconciliation.")


def main() -> None:
    p = argparse.ArgumentParser(description="Migrate ERIWATCH AI SQLite DB to PostgreSQL + PostGIS.")
    p.add_argument("--source", default=str(BACKEND_DIR / "eriwatch.db"))
    p.add_argument("--target", default=os.environ.get("TARGET_DATABASE_URL", ""))
    p.add_argument("--batch-size", type=int, default=1000)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    if not args.dry_run and not args.target:
        raise SystemExit("Provide --target or TARGET_DATABASE_URL environment variable.")
    migrate(Path(args.source), args.target, batch_size=args.batch_size, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
