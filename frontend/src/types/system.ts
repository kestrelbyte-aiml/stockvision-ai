export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  database_backend: string;
  database_connected: boolean;
  timestamp_utc: string;
}

export interface PhaseStatus {
  phase: number;
  name: string;
  status: "completed" | "in_progress" | "pending";
}

export interface SystemInfoResponse {
  app_name: string;
  current_phase: number;
  data_integrity_policy: string;
  supported_markets: string[];
  planned_models: string[];
  phases: PhaseStatus[];
}
