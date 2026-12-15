import type { PlaceCategory } from "./common";
import type { AccessibilitySummary } from "./accessibility";
import type { InspectionSummary } from "./inspections";

/**
 * Implemented in Python (`PlaceRecord` in `src/SeattleAsianLife/models.py`).
 *
 * Note on `cuisine`: preserves semicolon-separated normalized OSM cuisine tokens
 * (for example `"chinese;noodles"` or `"vietnamese;bakery"`).
 */
export interface PlaceRecord {
  place_id: string;
  name: string;
  collection?: string | null;
  category: PlaceCategory | string;
  source: string;
  source_id: string;
  cuisine?: string | null;
  address?: string | null;
  city?: string | null;
  zip_code?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  price?: number | null;
  menu_sample?: { item: string; reference_url: string; verified_at: string } | null;
  website?: string | null;
  opening_hours?: string | null;
  updated_at?: string | null;
}

/** Implemented in Python (`PlaceSearchRecord` in `models.py`). */
export interface Landmark {
  label: string;
  lat: number;
  lon: number;
}

export interface PlaceSearchRecord extends PlaceRecord {
  secondDistance?: number;
  distance_m?: number | null;
}

/** Implemented in Python (`SearchResult.status` in `models.py`). */
export type SearchStatus = "results" | "empty" | "invalid_origin" | "error";

/**
 * Implemented in Python (`SearchResult` in `models.py`) +
 * Architecture V2 pagination fields (`returned_count`, `limit`, `offset`).
 */
export interface SearchResult {
  starts?: Landmark[];
  status: SearchStatus;
  total_count: number;
  places: PlaceSearchRecord[];
  distance_unit: "meters";
  returned_count?: number | null;
  limit?: number | null;
  offset?: number | null;
  origin?: [number, number] | null;
  distance_caveat?: string | null;
  message?: string | null;
}

/** Implemented in Python (`PlaceDetailSummary` in `models.py`). */
export interface PlaceDetailSummary {
  place: PlaceSearchRecord;
  inspection_summary: InspectionSummary;
  /** Optional legacy snapshot. Dynamic accessibility comes from its own endpoint. */
  accessibility_summary?: AccessibilitySummary | null;
  missing_fields: string[];
  map_url?: string | null;
  directions_url?: string | null;
}

export type RequiredFacility = "verified_parking" | "bicycle_parking" | "transit";

/** Query parameters matching Python `search_places` and Architecture V2 `GET /api/v1/places`. */
export interface SearchPlacesParams {
  starts?: Landmark[];
  keyword?: string;
  collection?: string;
  category?: PlaceCategory | "";
  cuisine?: string;
  max_price?: number | null;
  origin_lat?: number | null;
  origin_lon?: number | null;
  max_distance_m?: number | null;
  open_now?: boolean;
  required_facility?: RequiredFacility | null;
  additional_facilities?: RequiredFacility[];
  free_parking?: boolean;
  facility_radius_m?: number | null;
  include_restricted_parking?: boolean;
  limit?: number;
  offset?: number;
}
