export type NavKey =
  | 'command-center'
  | 'map'
  | 'satellite'
  | 'change-detection'
  | 'digital-twins'
  | 'predictions'
  | 'encroachment'
  | 'water-quality'
  | 'health-index'
  | 'community'
  | 'agent'
  | 'alerts'
  | 'watershed'
  | 'reports'
  | 'authority';

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  role: 'authority' | 'analyst' | 'community';
  organization?: string | null;
}

export interface WaterBodySummary {
  id: string;
  name: string;
  district: string;
  state?: string;
  basin?: string;
  category: string;
  latitude: number;
  longitude: number;
  reference_area_km2: number;
  latest_area_km2?: number | null;
  fill_ratio_pct?: number | null;
  health_score?: number | null;
  health_rating?: string | null;
  delta_pct?: number;
  change_type?: string;
  data_source_type: string;
  monitoring_status?: string;
  boundary_geojson?: any;
  catchment_geojson?: any;
  catchment_area_km2?: number;
  is_anomalous?: boolean;
  anomaly_severity?: string;
  open_alerts?: number;
  latest_observation?: any;
}
