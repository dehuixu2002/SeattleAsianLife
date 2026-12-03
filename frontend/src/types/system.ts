/**
 * Proposed Architecture V2 system & data-status endpoint contracts
 * (`GET /api/v1/health` and `GET /api/v1/data-status`).
 */

export interface HealthStatusResponse {
  status: "ok" | "degraded" | "error";
  service: string;
  mode: "mock" | "live";
  timestamp: string;
}

export interface DataSourceStatusItem {
  source_key: string;
  label: string;
  available: boolean;
  status: "loaded" | "partial" | "not_loaded" | "unavailable" | "error";
  record_count: number | null;
  last_updated: string | null;
  note: string | null;
}

export interface DataStatusResponse {
  status: "ready" | "partial" | "unavailable";
  sources: DataSourceStatusItem[];
  caveat: string;
  generated_at: string;
}
