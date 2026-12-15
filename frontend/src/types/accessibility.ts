import type {
  ParkingAccessStatus,
  ParkingPricingStatus,
  ParkingVerificationStatus,
  ProposedFacilityType,
  TransportationMode,
} from "./common";

/** Proposed Architecture V2: per-field multi-source parking provenance metadata. */
export interface ParkingSourceProvenance {
  sdot_object_id?: string | null;
  sdot_buslic_id?: string | null;
  osm_id?: string | null;
  sdot_updated_at?: string | null;
  osm_updated_at?: string | null;
  access_conditions?: string | null;
  price_conditions?: string | null;
  verification_url?: string | null;
  verified_at?: string | null;
  notes?: string | null;
}

/**
 * Transportation & parking facility record.
 *
 * Core fields mirror `FacilityRecord` in `src/SeattleAsianLife/models.py`.
 * Optional V2 parking metadata (`access_status`, `verification_status`,
 * `pricing_status`, `source_provenance`) are Proposed Architecture V2
 * extensions from `docs/data_sources_and_contracts.md`.
 */
export interface FacilityRecord {
  facility_id: string;
  facility_type: ProposedFacilityType;
  name: string;
  latitude: number;
  longitude: number;
  source: string;
  source_id: string;
  address?: string | null;
  capacity?: number | null;
  parking_rate?: string | null;
  operating_hours?: string | null;
  restrictions?: string | null;
  route_ids?: string | null;
  updated_at?: string | null;
  /** Proposed Architecture V2 parking metadata. */
  access_status?: ParkingAccessStatus | null;
  verification_status?: ParkingVerificationStatus | null;
  pricing_status?: ParkingPricingStatus | null;
  source_provenance?: ParkingSourceProvenance | null;
  /** Proposed Parking V2 metadata. The backend will define the per-field encoding. */
  conflict_details?: Record<string, unknown> | null;
}

/** Implemented in Python (`NearbyFacilityRecord` in `models.py`). */
export interface NearbyFacilityRecord extends FacilityRecord {
  distance_m: number;
}

/** Implemented in Python (`CategoryAvailabilityStatus` in `models.py`). */
export type CategoryAvailabilityStatus =
  | "available"
  | "empty"
  | "not_loaded"
  | "error";

/** Category-level availability keys. These are not facility types or dataset IDs. */
export const AVAILABILITY_CATEGORIES = ["transit", "bicycle_parking", "car_parking"] as const;
export type AvailabilityCategory = (typeof AVAILABILITY_CATEGORIES)[number];

/** Implemented in Python (`CategoryAvailability` in `models.py`). */
export interface CategoryAvailability {
  status: CategoryAvailabilityStatus;
  record_count: number;
  nearby_count: number;
  message?: string | null;
}

/** Implemented in Python (`AccessibilityStatus` in `models.py`). */
export type AccessibilityStatus =
  | "available"
  | "empty"
  | "invalid_coordinates"
  | "unavailable"
  | "error";

/** Implemented in Python (`AccessibilitySummary` in `models.py`). */
export interface AccessibilitySummary {
  place_id: string;
  status: AccessibilityStatus;
  radius_m: number | null;
  distance_unit: "meters";
  distance_caveat: string;
  transit_stops: NearbyFacilityRecord[];
  bicycle_parking: NearbyFacilityRecord[];
  street_total?: number;
  car_parking: NearbyFacilityRecord[];
  destination?: [number, number] | null;
  mode?: TransportationMode | null;
  message?: string | null;
  source_availability?: Partial<Record<AvailabilityCategory, CategoryAvailability>> | null;
}

/** Query parameters matching Python `get_destination_accessibility` & V2 `/accessibility`. */
export interface AccessibilityQueryParams {
  mode?: TransportationMode | "";
  radius_m?: number;
  include_restricted_parking?: boolean;
  include_unverified_parking?: boolean;
  include_street_parking?: boolean;
}

/**
 * Shared mobility & 3-group parking visibility toggles aligned with
 * `.kiro/specs/seattle-asian-life/design.md` Section 6.
 */
export interface ParkingLayerVisibility {
  showTransitAndBike: boolean;
  showPublicPermissive: boolean;
  showRestrictedCustomer: boolean;
  showUnverified: boolean;
  showCurb?: boolean;
}

export const DEFAULT_PARKING_LAYER_VISIBILITY: ParkingLayerVisibility = {
  showTransitAndBike: true,
  showPublicPermissive: true,
  showRestrictedCustomer: true,
  showUnverified: false,
  showCurb: false,
};
