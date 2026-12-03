/**
 * Proposed Architecture V2 system & data-status endpoint contracts
 * (`GET /api/v1/health` and `GET /api/v1/data-status`).
 */

export interface HealthStatusResponse {
  status: "ok" | "degraded";
  package_version: string;
  api_version: "v1";
}

export const DATA_SOURCE_KEYS = [
  "places",
  "inspections",
  "metro_gtfs",
  "sound_transit_gtfs",
  "seattle_bike",
  "seattle_offstreet",
  "seattle_street",
  "osm_parking",
] as const;
export type DataSourceKey = (typeof DATA_SOURCE_KEYS)[number];

export interface DataSourceStatusItem {
  source_key: DataSourceKey;
  label: string;
  status: "loaded" | "not_loaded" | "error";
  record_count: number | null;
  /** Timestamp of the source data, when supplied by the snapshot. */
  last_updated: string | null;
  retrieved_at?: string | null;
  license?: string | null;
  attribution?: string | null;
  note: string | null;
}

export interface DataStatusResponse {
  status: "ready" | "partial" | "unavailable";
  sources: DataSourceStatusItem[];
  caveat: string;
  generated_at: string;
}
