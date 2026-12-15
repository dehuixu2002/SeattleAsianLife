import {
  AVAILABILITY_CATEGORIES,
  DATA_SOURCE_KEYS,
  PROPOSED_PARKING_FACILITY_TYPES,
  TRANSPORTATION_MODES,
  type AccessibilitySummary,
  type DataStatusResponse,
  type HealthStatusResponse,
  type InspectionHistoryResult,
  type PlaceDetailSummary,
  type SearchResult,
} from "../types";

type Check = (value: unknown) => boolean;
type Fields = Readonly<Record<string, Check>>;

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function fields(value: unknown, required: Fields, optional: Fields = {}): boolean {
  return isObject(value) &&
    Object.entries(required).every(([key, check]) => check(value[key])) &&
    Object.entries(optional).every(([key, check]) => !(key in value) || check(value[key]));
}

const string = (value: unknown) => typeof value === "string";
const number = (value: unknown) => typeof value === "number" && Number.isFinite(value);
const nonnegativeInteger = (value: unknown) =>
  typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
const oneOf = (...values: string[]): Check => (value) =>
  typeof value === "string" && values.includes(value);
const nullable = (check: Check): Check => (value) => value === null || check(value);
const array = (check: Check): Check => (value) => Array.isArray(value) && value.every(check);
const coordinates: Check = (value) =>
  Array.isArray(value) && value.length === 2 && value.every(number);

const menuSample: Check = (value) => fields(value, {
  item: (v) => typeof v === "string" && v.trim().length > 0,
  reference_url: (v) => typeof v === "string" && /^https:\/\/[^/\s]+/i.test(v),
  verified_at: (v) => typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v),
});

const place: Check = (value) => isObject(value) &&
  (value.menu_sample == null || (typeof value.price === "number" && value.price > 0)) &&
  fields(value, {
  place_id: string, name: string, category: string, source: string, source_id: string,
}, {
  collection: nullable(string), cuisine: nullable(string), address: nullable(string), city: nullable(string),
  zip_code: nullable(string), latitude: nullable(number), longitude: nullable(number),
  menu_sample: nullable(menuSample),
  price: nullable(number), website: nullable(string), opening_hours: nullable(string),
  updated_at: nullable(string), distance_m: nullable(number),
});

const violation: Check = (value) => fields(value, {
  violation_type: nullable(string), violation_description: nullable(string),
  violation_points: nullable(number),
});
const inspectionEvent: Check = (value) => fields(value, {
  inspection_id: string, establishment_id: string, inspection_serial_num: string,
  business_name: string, inspection_date: string, inspection_result: string,
  violations: array(violation), source: string,
}, {
  address: nullable(string), city: nullable(string), zip_code: nullable(string),
  inspection_type: nullable(string), inspection_score: nullable(number), grade: nullable(string),
  inspection_closed_business: nullable(string),
});
const inspectionIdentity = {
  place_id: string,
  status: oneOf("available", "unavailable", "uncertain", "error"),
  match_status: oneOf("confirmed", "uncertain", "unmatched"),
  source: string, disclaimer: string,
};
const inspectionOptional = {
  establishment_id: nullable(string),
  message: nullable(string),
  error_detail: nullable(string),
};
const inspectionSummary: Check = (value) => fields(value, {
  ...inspectionIdentity, latest_inspection: nullable(inspectionEvent),
}, inspectionOptional);

const parkingProvenance: Check = (value) => fields(value, {}, {
  sdot_object_id: nullable(string), sdot_buslic_id: nullable(string), osm_id: nullable(string),
  sdot_updated_at: nullable(string), osm_updated_at: nullable(string),
  access_conditions: nullable(string), price_conditions: nullable(string),
  verification_url: nullable(string), verified_at: nullable(string),
  notes: nullable(string),
});
const nearbyFacility: Check = (value) => fields(value, {
  facility_id: string, facility_type: oneOf(...PROPOSED_PARKING_FACILITY_TYPES),
  name: string, latitude: number, longitude: number, source: string, source_id: string,
  distance_m: number,
}, {
  address: nullable(string), capacity: nullable(nonnegativeInteger), parking_rate: nullable(string),
  operating_hours: nullable(string), restrictions: nullable(string), route_ids: nullable(string),
  updated_at: nullable(string),
  access_status: nullable(oneOf(
    "public", "permissive", "customers", "permit", "private", "prohibited", "unknown",
  )),
  verification_status: nullable(oneOf(
    "source_verified", "cross_source_matched", "manually_verified", "unverified", "conflict_flagged",
  )),
  pricing_status: nullable(oneOf("paid", "free", "free_with_validation", "unknown")),
  source_provenance: nullable(parkingProvenance),
  conflict_details: nullable(isObject),
});
const categoryAvailability: Check = (value) => fields(value, {
  status: oneOf("available", "empty", "not_loaded", "error"),
  record_count: nonnegativeInteger, nearby_count: nonnegativeInteger,
}, { message: nullable(string) });

export function isSearchResult(value: unknown): value is SearchResult {
  return fields(value, {
    status: oneOf("results", "empty", "invalid_origin", "error"),
    total_count: nonnegativeInteger, places: array(place), distance_unit: oneOf("meters"),
  }, {
    returned_count: nullable(nonnegativeInteger),
    limit: nullable(nonnegativeInteger),
    offset: nullable(nonnegativeInteger),
    origin: nullable(coordinates),
    distance_caveat: nullable(string),
    message: nullable(string),
  });
}

export function isAccessibilitySummary(value: unknown): value is AccessibilitySummary {
  return fields(value, {
    place_id: string, status: oneOf("available", "empty", "invalid_coordinates", "unavailable", "error"),
    radius_m: nullable(number), distance_unit: oneOf("meters"), distance_caveat: string,
    transit_stops: array(nearbyFacility), bicycle_parking: array(nearbyFacility),
    car_parking: array(nearbyFacility),
  }, {
    street_total: nonnegativeInteger, destination: nullable(coordinates), mode: nullable(oneOf(...TRANSPORTATION_MODES)),
    message: nullable(string),
    source_availability: nullable((val) => isObject(val) &&
      Object.entries(val).every(([key, item]) =>
        AVAILABILITY_CATEGORIES.some((category) => category === key) && categoryAvailability(item))),
  });
}

export function isPlaceDetailSummary(value: unknown): value is PlaceDetailSummary {
  return fields(value, {
    place, inspection_summary: inspectionSummary, missing_fields: array(string),
  }, {
    accessibility_summary: nullable(isAccessibilitySummary),
    map_url: nullable(string), directions_url: nullable(string),
  });
}

export function isInspectionHistory(value: unknown): value is InspectionHistoryResult {
  return fields(value, {
    ...inspectionIdentity, inspections: array(inspectionEvent),
  }, { ...inspectionOptional, latest_inspection: nullable(inspectionEvent) });
}

export function isHealthResponse(value: unknown): value is HealthStatusResponse {
  return fields(value, {
    status: oneOf("ok", "degraded"), package_version: string, api_version: oneOf("v1"),
  });
}

export function isDataStatusResponse(value: unknown): value is DataStatusResponse {
  return fields(value, {
    status: oneOf("ready", "partial", "unavailable"), caveat: string, generated_at: string,
    sources: array((value) => fields(value, {
      source_key: oneOf(...DATA_SOURCE_KEYS), label: string,
      status: oneOf("loaded", "not_loaded", "error"), record_count: nullable(nonnegativeInteger),
      last_updated: nullable(string), note: nullable(string),
    }, { retrieved_at: nullable(string), license: nullable(string), attribution: nullable(string) })),
  });
}
