"""Normalized relational ORM models for ERIWATCH AI.

Covers all 19 core entities specified in the architecture. Geographic geometries
are stored as GeoJSON text for portable SQLite zero-config execution and map directly
to PostGIS geometry(Polygon/Point, 4326) columns in `backend/sql/postgis_schema.sql`.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="community", nullable=False)  # authority, analyst, community
    organization: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WaterBody(Base):
    __tablename__ = "water_bodies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)  # e.g., WB-TN-001
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    district: Mapped[str] = mapped_column(String(128), nullable=False)
    state: Mapped[str] = mapped_column(String(64), default="Tamil Nadu")
    basin: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)  # reservoir, lake, tank, wetland, pond
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    reference_area_km2: Mapped[float] = mapped_column(Float, nullable=False)
    elevation_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    primary_use: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    data_source_type: Mapped[str] = mapped_column(String(32), default="demonstration")  # demonstration | real
    source_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    monitoring_status: Mapped[str] = mapped_column(String(32), default="active")
    # South India Hydrographic Expansion metadata (nullable for backwards compatibility)
    alternative_names: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    taluk: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    sub_basin: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    watershed: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    village: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    source_dataset: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    source_feature_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    import_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    observation_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    provenance_type: Mapped[str] = mapped_column(String(48), default="demonstration")  # official_source | derived | demonstration | schematic
    verification_status: Mapped[str] = mapped_column(String(48), default="unverified")  # field_verified | source_mapped | unverified
    original_crs: Mapped[str] = mapped_column(String(64), default="EPSG:4326")
    source_properties: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    catchment_geojson: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    catchment_area_km2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    boundaries = relationship("WaterBodyBoundary", back_populates="water_body", cascade="all, delete-orphan")
    observations = relationship("WaterSpreadObservation", back_populates="water_body", cascade="all, delete-orphan")
    rainfall = relationship("RainfallObservation", back_populates="water_body", cascade="all, delete-orphan")
    anomalies = relationship("AnomalyResult", back_populates="water_body", cascade="all, delete-orphan")
    forecasts = relationship("ForecastResult", back_populates="water_body", cascade="all, delete-orphan")
    health_assessments = relationship("WaterHealthAssessment", back_populates="water_body", cascade="all, delete-orphan")
    community_reports = relationship("CommunityReport", back_populates="water_body", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="water_body", cascade="all, delete-orphan")
    inspections = relationship("InspectionAssignment", back_populates="water_body", cascade="all, delete-orphan")


class WaterBodyBoundary(Base):
    __tablename__ = "water_body_boundaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    geojson: Mapped[dict] = mapped_column(JSON, nullable=False)
    area_km2: Mapped[float] = mapped_column(Float, nullable=False)
    perimeter_km: Mapped[float] = mapped_column(Float, nullable=False)
    source: Mapped[str] = mapped_column(String(128), default="demonstration_osm_approx")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    water_body = relationship("WaterBody", back_populates="boundaries")


class SatelliteScene(Base):
    __tablename__ = "satellite_scenes"

    id: Mapped[str] = mapped_column(String(128), primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    platform: Mapped[str] = mapped_column(String(64), default="Sentinel-2A/B")
    product_level: Mapped[str] = mapped_column(String(32), default="L2A")
    tile_id: Mapped[str] = mapped_column(String(64), nullable=False)
    acquisition_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    cloud_cover_pct: Mapped[float] = mapped_column(Float, nullable=False)
    shadow_cover_pct: Mapped[float] = mapped_column(Float, default=0.0)
    quality_flag: Mapped[str] = mapped_column(String(32), default="good")  # good | moderate | poor
    bands_used: Mapped[list] = mapped_column(JSON, default=list)
    resolution_m: Mapped[int] = mapped_column(Integer, default=10)
    data_source_type: Mapped[str] = mapped_column(String(32), default="demonstration")
    scene_file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WaterSpreadObservation(Base):
    __tablename__ = "water_spread_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    scene_id: Mapped[Optional[str]] = mapped_column(String(128), ForeignKey("satellite_scenes.id", ondelete="SET NULL"), nullable=True)
    observation_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    water_area_km2: Mapped[float] = mapped_column(Float, nullable=False)
    fill_ratio_pct: Mapped[float] = mapped_column(Float, nullable=False)
    ndwi_mean: Mapped[float] = mapped_column(Float, nullable=False)
    mndwi_mean: Mapped[float] = mapped_column(Float, nullable=False)
    ndwi_threshold: Mapped[float] = mapped_column(Float, default=0.0)
    mndwi_threshold: Mapped[float] = mapped_column(Float, default=0.0)
    cloud_cover_pct: Mapped[float] = mapped_column(Float, default=0.0)
    turbidity_proxy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # NDTI proxy
    vegetation_proxy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # NDVI proxy
    algal_proxy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # NDCI-like proxy
    reliability_score: Mapped[float] = mapped_column(Float, default=0.85)
    data_source_type: Mapped[str] = mapped_column(String(32), default="demonstration")
    method: Mapped[str] = mapped_column(String(64), default="MNDWI_Otsu")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    water_body = relationship("WaterBody", back_populates="observations")


class RainfallObservation(Base):
    __tablename__ = "rainfall_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    observation_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    rainfall_mm: Mapped[float] = mapped_column(Float, nullable=False)
    seasonal_normal_mm: Mapped[float] = mapped_column(Float, nullable=False)
    source: Mapped[str] = mapped_column(String(128), default="demonstration_tn_climatology")
    data_source_type: Mapped[str] = mapped_column(String(32), default="demonstration")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    water_body = relationship("WaterBody", back_populates="rainfall")


class ChangeDetectionResult(Base):
    __tablename__ = "change_detection_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    baseline_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    comparison_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    baseline_area_km2: Mapped[float] = mapped_column(Float, nullable=False)
    comparison_area_km2: Mapped[float] = mapped_column(Float, nullable=False)
    delta_area_km2: Mapped[float] = mapped_column(Float, nullable=False)
    delta_pct: Mapped[float] = mapped_column(Float, nullable=False)
    change_type: Mapped[str] = mapped_column(String(64), nullable=False)  # expansion | reduction | stable | unusual
    seasonal_adjusted: Mapped[bool] = mapped_column(Boolean, default=True)
    reliability_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    details_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AnomalyResult(Base):
    __tablename__ = "anomaly_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    observation_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    is_anomaly: Mapped[bool] = mapped_column(Boolean, default=False)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    seasonal_z_score: Mapped[float] = mapped_column(Float, default=0.0)
    severity: Mapped[str] = mapped_column(String(32), default="low")  # low | moderate | high
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    feature_contributions: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    model_version: Mapped[str] = mapped_column(String(64), default="isolation_forest_v1.0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    water_body = relationship("WaterBody", back_populates="anomalies")


class ForecastResult(Base):
    __tablename__ = "forecast_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    target_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    horizon_months: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_area_km2: Mapped[float] = mapped_column(Float, nullable=False)
    lower_bound_km2: Mapped[float] = mapped_column(Float, nullable=False)
    upper_bound_km2: Mapped[float] = mapped_column(Float, nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    is_experimental: Mapped[bool] = mapped_column(Boolean, default=True)
    metrics_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    confidence_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    water_body = relationship("WaterBody", back_populates="forecasts")


class DigitalTwinSnapshot(Base):
    __tablename__ = "digital_twin_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    snapshot_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    latest_area_km2: Mapped[float] = mapped_column(Float, nullable=False)
    seasonal_median_km2: Mapped[float] = mapped_column(Float, nullable=False)
    health_score: Mapped[float] = mapped_column(Float, nullable=False)
    active_alerts: Mapped[int] = mapped_column(Integer, default=0)
    state_json: Mapped[dict] = mapped_column(JSON, default=dict)


class WaterHealthAssessment(Base):
    __tablename__ = "water_health_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    assessment_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    composite_score: Mapped[float] = mapped_column(Float, nullable=False)
    rating: Mapped[str] = mapped_column(String(32), nullable=False)  # Good | Fair | Watch | Critical
    component_scores: Mapped[dict] = mapped_column(JSON, nullable=False)
    weights_used: Mapped[dict] = mapped_column(JSON, nullable=False)
    methodology_note: Mapped[str] = mapped_column(Text, nullable=False)

    water_body = relationship("WaterBody", back_populates="health_assessments")


class CommunityReport(Base):
    __tablename__ = "community_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)  # pollution | water_level | vegetation | maintenance | boundary_change
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    photo_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reporter_alias: Mapped[str] = mapped_column(String(128), default="Anonymous Citizen")
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending | verified | dismissed | duplicate
    duplicate_of_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("community_reports.id", ondelete="SET NULL"), nullable=True)
    moderator_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    water_body = relationship("WaterBody", back_populates="community_reports")


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    investigation_id: Mapped[int] = mapped_column(Integer, ForeignKey("investigation_reports.id", ondelete="CASCADE"), index=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)  # satellite | rainfall | anomaly | forecast | community | health_index
    source_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    value_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    investigation = relationship("InvestigationReport", back_populates="evidence_items")


class InvestigationReport(Base):
    __tablename__ = "investigation_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    observation_summary: Mapped[str] = mapped_column(Text, nullable=False)
    ai_assessment: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    uncertainty_statement: Mapped[str] = mapped_column(Text, nullable=False)
    priority_level: Mapped[str] = mapped_column(String(32), default="medium")  # low | medium | high
    tool_trace: Mapped[list] = mapped_column(JSON, default=list)
    structured_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    agent_version: Mapped[str] = mapped_column(String(64), default="eriwatch_agent_v1.0")
    generated_by: Mapped[str] = mapped_column(String(128), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    evidence_items = relationship("EvidenceRecord", back_populates="investigation", cascade="all, delete-orphan")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    priority: Mapped[str] = mapped_column(String(32), nullable=False)  # high | medium | low
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    observation_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open")  # open | acknowledged | inspecting | resolved
    rule_id: Mapped[str] = mapped_column(String(64), default="RULE-SEASONAL-VAR-01")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    water_body = relationship("WaterBody", back_populates="alerts")


class InspectionAssignment(Base):
    __tablename__ = "inspection_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    water_body_id: Mapped[str] = mapped_column(String(64), ForeignKey("water_bodies.id", ondelete="CASCADE"), index=True)
    alert_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("alerts.id", ondelete="SET NULL"), nullable=True)
    assigned_to: Mapped[str] = mapped_column(String(128), nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="medium")
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="scheduled")  # scheduled | in_progress | completed | cancelled
    due_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    water_body = relationship("WaterBody", back_populates="inspections")
    records = relationship("InspectionRecord", back_populates="assignment", cascade="all, delete-orphan")


class InspectionRecord(Base):
    __tablename__ = "inspection_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    assignment_id: Mapped[int] = mapped_column(Integer, ForeignKey("inspection_assignments.id", ondelete="CASCADE"), index=True)
    inspector_name: Mapped[str] = mapped_column(String(128), nullable=False)
    field_notes: Mapped[str] = mapped_column(Text, nullable=False)
    observed_condition: Mapped[str] = mapped_column(String(64), nullable=False)
    verified_issue: Mapped[bool] = mapped_column(Boolean, default=False)
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    assignment = relationship("InspectionAssignment", back_populates="records")


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    model_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active")
    evaluation_metrics: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), default="system")
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    details: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DatasetRegistry(Base):
    __tablename__ = "dataset_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_key: Mapped[str] = mapped_column(String(96), unique=True, index=True, nullable=False)
    dataset_name: Mapped[str] = mapped_column(String(255), nullable=False)
    publisher: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str] = mapped_column(String(512), nullable=False)
    license: Mapped[str] = mapped_column(String(255), default="Government Open Data / Non-commercial attribution")
    download_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    publication_date: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    geographic_coverage: Mapped[str] = mapped_column(String(255), nullable=False)
    crs: Mapped[str] = mapped_column(String(64), default="EPSG:4326")
    min_feature_size: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    feature_count: Mapped[int] = mapped_column(Integer, default=0)
    import_status: Mapped[str] = mapped_column(String(64), default="discovered_not_downloaded")  # imported | discovered_not_downloaded | demonstration | partial | failed
    known_limitations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RiverSegment(Base):
    __tablename__ = "river_segments"

    id: Mapped[str] = mapped_column(String(96), primary_key=True, index=True)
    official_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    alternative_names: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    segment_geojson: Mapped[dict] = mapped_column(JSON, nullable=False)
    original_geojson: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    river_classification: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # major_river | minor_river | tributary | stream | seasonal_stream | drainage_channel | irrigation_canal | water_transfer_channel
    state: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    district: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    basin: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    sub_basin: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    watershed: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    upstream_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    downstream_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    connected_water_body_ids: Mapped[list] = mapped_column(JSON, default=list)
    min_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True, index=True)
    max_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True, index=True)
    min_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True, index=True)
    max_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True, index=True)
    source_dataset: Mapped[str] = mapped_column(String(128), default="eriwatch_schematic")
    source_feature_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    provenance_type: Mapped[str] = mapped_column(String(48), default="schematic")  # official_source | derived | demonstration | schematic
    verification_status: Mapped[str] = mapped_column(String(48), default="unverified")
    original_crs: Mapped[str] = mapped_column(String(64), default="EPSG:4326")
    import_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
