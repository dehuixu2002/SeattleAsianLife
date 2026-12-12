import type {
  AccessibilityStatus,
  AccessibilitySummary,
  CategoryAvailability,
} from "./accessibility";
import type { PlaceCategory } from "./common";
import type { SearchResult } from "./places";

type CategoryAvailabilityStatus = CategoryAvailability["status"];

export type AiOriginId =
  | "none"
  | "uw-red-square"
  | "uw-allen"
  | "uw-odegaard"
  | "uw-hub"
  | "device_location"
  | "map_point";

export type AiPreferenceMode = "cycling" | "transit" | "driving";
export type AiInspectionPreference = "satisfactory" | "verified";

export interface AiParsedFilters {
  keyword: string | null;
  category: PlaceCategory | null;
  cuisine: string | null;
  max_price: number | null;
  origin_id: AiOriginId;
  max_distance_m: number | null;
  facility_preference: AiPreferenceMode | null;
  accessibility_radius_m: number;
  inspection_preference?: AiInspectionPreference | null;
}

export interface AiInspectionEvidence {
  place_id: string;
  place_name: string;
  match_status: "confirmed" | "uncertain" | "unmatched";
  inspection_status: "available" | "unavailable" | "uncertain" | "error";
  latest_result?: string | null;
  latest_date?: string | null;
  latest_score?: number | null;
  summary: string;
}

export interface AiOriginContext {
  active_origin_id: AiOriginId;
  active_origin_label: string | null;
  has_device_location: boolean;
  has_map_origin: boolean;
}

export interface AiExecutionOrigin {
  device_lat: number | null;
  device_lon: number | null;
  map_lat: number | null;
  map_lon: number | null;
}

export interface AiSearchRequest {
  query: string;
  origin_context: AiOriginContext;
  execution_origin?: AiExecutionOrigin | null;
  previous_filters?: AiParsedFilters | null;
  include_restricted_parking?: boolean;
  include_unverified_parking?: boolean;
}

export interface AiFacilityEvidence {
  place_id: string;
  place_name: string;
  preference: AiPreferenceMode;
  evidence_status: "confirmed" | "unknown" | "source_error";
  matched_count: number;
  nearest_distance_m: number | null;
  facility_names: string[];
  category_status: CategoryAvailabilityStatus | AccessibilityStatus;
  summary: string;
  accessibility?: AccessibilitySummary | null;
}

export interface AiRelaxationOption {
  id: string;
  label: string;
  changed_field: string;
  extra_count: number;
  filters: AiParsedFilters;
}

export interface AiTraceSummary {
  model: string | null;
  tools_called: string[];
  tool_calls_used: number;
  max_tool_calls: number;
  duration_ms: number;
  error_type: string | null;
}

export interface AiSearchResponse {
  status: "ok" | "empty" | "needs_location" | "model_error" | "validation_error";
  parsed_filters: AiParsedFilters;
  search_result: SearchResult | null;
  explanation: string;
  facility_evidence: AiFacilityEvidence[];
  inspection_evidence?: AiInspectionEvidence[];
  relaxations: AiRelaxationOption[];
  warnings: string[];
  unverifiable_notices: string[];
  missing_location_options: Array<"locate_me" | "pick_on_map">;
  origin_label: string | null;
  trace: AiTraceSummary;
  error_message: string | null;
}
