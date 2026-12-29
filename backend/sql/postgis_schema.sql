-- ERIWATCH AI — PostgreSQL + PostGIS Production Schema
-- Run via Docker Compose (docker-compose.yml) or psql against a PostGIS-enabled database.

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'community',
    organization VARCHAR(255),
    password_hash VARCHAR(255) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS water_bodies (
    id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    district VARCHAR(128) NOT NULL,
    state VARCHAR(64) DEFAULT 'Tamil Nadu',
    basin VARCHAR(128) NOT NULL,
    category VARCHAR(64) NOT NULL,
    location GEOMETRY(Point, 4326) NOT NULL,
    reference_area_km2 DOUBLE PRECISION NOT NULL,
    elevation_m DOUBLE PRECISION,
    primary_use VARCHAR(255),
    data_source_type VARCHAR(32) DEFAULT 'demonstration',
    source_notes TEXT,
    monitoring_status VARCHAR(32) DEFAULT 'active',
    catchment_geom GEOMETRY(Polygon, 4326),
    catchment_area_km2 DOUBLE PRECISION,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_water_bodies_location ON water_bodies USING GIST (location);
CREATE INDEX IF NOT EXISTS idx_water_bodies_catchment ON water_bodies USING GIST (catchment_geom);

CREATE TABLE IF NOT EXISTS water_body_boundaries (
    id SERIAL PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    version INT DEFAULT 1,
    boundary_geom GEOMETRY(Polygon, 4326) NOT NULL,
    area_km2 DOUBLE PRECISION NOT NULL,
    perimeter_km DOUBLE PRECISION NOT NULL,
    source VARCHAR(128) DEFAULT 'demonstration_osm_approx',
    is_active BOOLEAN DEFAULT TRUE,
    captured_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_wb_boundaries_geom ON water_body_boundaries USING GIST (boundary_geom);

CREATE TABLE IF NOT EXISTS satellite_scenes (
    id VARCHAR(128) PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    platform VARCHAR(64) DEFAULT 'Sentinel-2A/B',
    product_level VARCHAR(32) DEFAULT 'L2A',
    tile_id VARCHAR(64) NOT NULL,
    acquisition_date TIMESTAMPTZ NOT NULL,
    cloud_cover_pct DOUBLE PRECISION NOT NULL,
    shadow_cover_pct DOUBLE PRECISION DEFAULT 0.0,
    quality_flag VARCHAR(32) DEFAULT 'good',
    bands_used JSONB DEFAULT '[]'::jsonb,
    resolution_m INT DEFAULT 10,
    data_source_type VARCHAR(32) DEFAULT 'demonstration',
    scene_file_path VARCHAR(512),
    metadata_json JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS water_spread_observations (
    id SERIAL PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    scene_id VARCHAR(128) REFERENCES satellite_scenes(id) ON DELETE SET NULL,
    observation_date TIMESTAMPTZ NOT NULL,
    water_area_km2 DOUBLE PRECISION NOT NULL,
    fill_ratio_pct DOUBLE PRECISION NOT NULL,
    ndwi_mean DOUBLE PRECISION NOT NULL,
    mndwi_mean DOUBLE PRECISION NOT NULL,
    ndwi_threshold DOUBLE PRECISION DEFAULT 0.0,
    mndwi_threshold DOUBLE PRECISION DEFAULT 0.0,
    cloud_cover_pct DOUBLE PRECISION DEFAULT 0.0,
    turbidity_proxy DOUBLE PRECISION,
    vegetation_proxy DOUBLE PRECISION,
    algal_proxy DOUBLE PRECISION,
    reliability_score DOUBLE PRECISION DEFAULT 0.85,
    data_source_type VARCHAR(32) DEFAULT 'demonstration',
    method VARCHAR(64) DEFAULT 'MNDWI_Otsu',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rainfall_observations (
    id SERIAL PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    observation_date TIMESTAMPTZ NOT NULL,
    rainfall_mm DOUBLE PRECISION NOT NULL,
    seasonal_normal_mm DOUBLE PRECISION NOT NULL,
    source VARCHAR(128) DEFAULT 'demonstration_tn_climatology',
    data_source_type VARCHAR(32) DEFAULT 'demonstration',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS change_detection_results (
    id SERIAL PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    baseline_date TIMESTAMPTZ NOT NULL,
    comparison_date TIMESTAMPTZ NOT NULL,
    baseline_area_km2 DOUBLE PRECISION NOT NULL,
    comparison_area_km2 DOUBLE PRECISION NOT NULL,
    delta_area_km2 DOUBLE PRECISION NOT NULL,
    delta_pct DOUBLE PRECISION NOT NULL,
    change_type VARCHAR(64) NOT NULL,
    seasonal_adjusted BOOLEAN DEFAULT TRUE,
    reliability_note TEXT,
    details_json JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS anomaly_results (
    id SERIAL PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    observation_date TIMESTAMPTZ NOT NULL,
    is_anomaly BOOLEAN DEFAULT FALSE,
    anomaly_score DOUBLE PRECISION NOT NULL,
    seasonal_z_score DOUBLE PRECISION DEFAULT 0.0,
    severity VARCHAR(32) DEFAULT 'low',
    reason TEXT NOT NULL,
    feature_contributions JSONB,
    model_version VARCHAR(64) DEFAULT 'isolation_forest_v1.0',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS forecast_results (
    id SERIAL PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    generated_at TIMESTAMPTZ DEFAULT NOW(),
    target_date TIMESTAMPTZ NOT NULL,
    horizon_months INT NOT NULL,
    predicted_area_km2 DOUBLE PRECISION NOT NULL,
    lower_bound_km2 DOUBLE PRECISION NOT NULL,
    upper_bound_km2 DOUBLE PRECISION NOT NULL,
    model_name VARCHAR(64) NOT NULL,
    model_version VARCHAR(64) NOT NULL,
    is_experimental BOOLEAN DEFAULT TRUE,
    metrics_json JSONB,
    confidence_note TEXT
);

CREATE TABLE IF NOT EXISTS community_reports (
    id SERIAL PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    category VARCHAR(64) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    location GEOMETRY(Point, 4326) NOT NULL,
    photo_filename VARCHAR(255),
    reporter_alias VARCHAR(128) DEFAULT 'Anonymous Citizen',
    status VARCHAR(32) DEFAULT 'pending',
    duplicate_of_id INT REFERENCES community_reports(id) ON DELETE SET NULL,
    moderator_note TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS investigation_reports (
    id SERIAL PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    observation_summary TEXT NOT NULL,
    ai_assessment TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    uncertainty_statement TEXT NOT NULL,
    priority_level VARCHAR(32) DEFAULT 'medium',
    tool_trace JSONB DEFAULT '[]'::jsonb,
    structured_payload JSONB DEFAULT '{}'::jsonb,
    agent_version VARCHAR(64) DEFAULT 'eriwatch_agent_v1.0',
    generated_by VARCHAR(128) DEFAULT 'system',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS evidence_records (
    id SERIAL PRIMARY KEY,
    investigation_id INT REFERENCES investigation_reports(id) ON DELETE CASCADE,
    source_type VARCHAR(64) NOT NULL,
    source_ref VARCHAR(128) NOT NULL,
    summary TEXT NOT NULL,
    value_json JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    priority VARCHAR(32) NOT NULL,
    alert_type VARCHAR(64) NOT NULL,
    reason TEXT NOT NULL,
    evidence_summary TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    observation_date TIMESTAMPTZ NOT NULL,
    status VARCHAR(32) DEFAULT 'open',
    rule_id VARCHAR(64) DEFAULT 'RULE-SEASONAL-VAR-01',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inspection_assignments (
    id SERIAL PRIMARY KEY,
    water_body_id VARCHAR(64) REFERENCES water_bodies(id) ON DELETE CASCADE,
    alert_id INT REFERENCES alerts(id) ON DELETE SET NULL,
    assigned_to VARCHAR(128) NOT NULL,
    priority VARCHAR(32) DEFAULT 'medium',
    objective TEXT NOT NULL,
    status VARCHAR(32) DEFAULT 'scheduled',
    due_date TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inspection_records (
    id SERIAL PRIMARY KEY,
    assignment_id INT REFERENCES inspection_assignments(id) ON DELETE CASCADE,
    inspector_name VARCHAR(128) NOT NULL,
    field_notes TEXT NOT NULL,
    observed_condition VARCHAR(64) NOT NULL,
    verified_issue BOOLEAN DEFAULT FALSE,
    inspected_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS model_versions (
    id SERIAL PRIMARY KEY,
    model_key VARCHAR(64) UNIQUE NOT NULL,
    display_name VARCHAR(128) NOT NULL,
    version VARCHAR(32) NOT NULL,
    algorithm VARCHAR(128) NOT NULL,
    status VARCHAR(32) DEFAULT 'active',
    evaluation_metrics JSONB,
    notes TEXT,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    actor VARCHAR(128) NOT NULL,
    actor_role VARCHAR(32) DEFAULT 'system',
    action VARCHAR(128) NOT NULL,
    entity_type VARCHAR(64) NOT NULL,
    entity_id VARCHAR(128),
    details JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
