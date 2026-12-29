"""ERIWATCH AI FastAPI Application Entry Point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.hydrography_routes import router as hydrography_router
from app.api.routes import router as api_router
from app.core.config import settings
from app.db.seed import seed_database
from app.db.session import Base, SessionLocal, engine
from app.intelligence.geo_ingestion import ensure_south_india_schema_and_registry


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_south_india_schema_and_registry(db)
        seed_database(db)
        ensure_south_india_schema_and_registry(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Environmental Intelligence & Water Resource Management Platform (BEACHHACK SEASON 08 — Track 06)",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "data_mode": settings.DATA_MODE,
    }


app.include_router(api_router, prefix="/api")
app.include_router(hydrography_router, prefix="/api")
