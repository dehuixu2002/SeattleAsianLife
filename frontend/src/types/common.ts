/**
 * Shared constants, unions, async state, and error contracts for SeattleAsianLife.
 *
 * Contract status key:
 * - "Implemented in Python": mirrors `src/SeattleAsianLife/models.py` directly.
 * - "Proposed Architecture V2": planned extension in `docs/data_sources_and_contracts.md`
 *   and `.kiro/specs/seattle-asian-life/design.md` (not yet emitted by Python models).
 */

/** Implemented in Python: canonical distance unit across search and accessibility. */
export const DISTANCE_UNIT = "meters" as const;

/** Implemented in Python: meters per kilometer conversion constant. */
export const METERS_PER_KM = 1000.0;

/** Implemented in Python: meters per mile conversion constant. */
export const METERS_PER_MILE = 1609.344;

/** Implemented in Python: mandatory food-safety disclaimer text. */
export const INSPECTION_DISCLAIMER =
  "Historical inspection records reflect conditions observed on the recorded inspection date and do not guarantee current food safety." as const;

/** Implemented in Python: mandatory straight-line distance caveat text. */
export const DISTANCE_CAVEAT =
  "Distances are straight-line geographic distances in meters, not actual walking, cycling, or driving route distances or travel times." as const;

/** Implemented in Python: canonical place categories. */
export const PLACE_CATEGORIES = [
  "restaurant",
  "cafe",
  "grocery",
  "cultural",
  "other",
] as const;

export type PlaceCategory = (typeof PLACE_CATEGORIES)[number];

/** Implemented in Python: canonical transportation/parking facility types. */
export const FACILITY_TYPES = [
  "bus_stop",
  "light_rail_station",
  "bicycle_rack",
  "car_parking_lot",
  "parking_garage",
  "street_parking",
] as const;

export type FacilityType = (typeof FACILITY_TYPES)[number];

/** Proposed Architecture V2: seventh parking facility type for unknown SDOT lots/garages. */
export const PROPOSED_PARKING_FACILITY_TYPES = [
  ...FACILITY_TYPES,
  "offstreet_parking_unknown",
] as const;

export type ProposedFacilityType = (typeof PROPOSED_PARKING_FACILITY_TYPES)[number];

/** Implemented in Python: canonical travel modes. */
export const TRANSPORTATION_MODES = [
  "walking",
  "cycling",
  "transit",
  "driving",
] as const;

export type TransportationMode = (typeof TRANSPORTATION_MODES)[number];

/** Group 1 UI layer: Transit & Bike nodes (always available on map). */
export const TRANSIT_BIKE_FACILITY_TYPES: readonly FacilityType[] = [
  "bus_stop",
  "light_rail_station",
  "bicycle_rack",
];

/** Group 2 UI layer: Public & Verified Parking (visible when toggled on). */
export const VERIFIED_PARKING_FACILITY_TYPES: readonly FacilityType[] = [
  "car_parking_lot",
  "parking_garage",
  "street_parking",
];

/** Proposed Architecture V2 Group 3 UI layer: Unverified SDOT/OSM parking (hidden by default). */
export const UNVERIFIED_PARKING_FACILITY_TYPES: readonly ProposedFacilityType[] = [
  "offstreet_parking_unknown",
];

/** Proposed Architecture V2: parking access status taxonomy. */
export type ParkingAccessStatus =
  | "public"
  | "permissive"
  | "customers"
  | "permit"
  | "private"
  | "prohibited"
  | "unknown";

/** Proposed Architecture V2: multi-source parking verification status. */
export type ParkingVerificationStatus =
  | "source_verified"
  | "cross_source_matched"
  | "manually_verified"
  | "unverified"
  | "conflict_flagged";

/** Proposed Architecture V2: parking pricing taxonomy. */
export type ParkingPricingStatus =
  | "paid"
  | "free"
  | "free_with_validation"
  | "unknown";

/** Implemented in Python / V2 UI: non-destructive request lifecycle wrapper. */
export type AsyncStatus = "idle" | "loading" | "success" | "error";

export interface AsyncState<T> {
  status: AsyncStatus;
  data: T | null;
  error: ApiErrorPayload | null;
  lastUpdatedAt: string | null;
}

/** Proposed Architecture V2: REST API structured error detail item. */
export interface ApiErrorDetail {
  field?: string | null;
  reason: string;
}

/** Proposed Architecture V2: REST API structured error payload. */
export interface ApiErrorPayload {
  code: string;
  message: string;
  httpStatus?: number;
  details?: ApiErrorDetail[];
}

/** Proposed Architecture V2: REST API error envelope `{ error: { ... } }`. */
export interface ApiErrorEnvelope {
  error: ApiErrorPayload;
}
