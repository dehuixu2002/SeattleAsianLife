import { haversineMeters } from "./distance";
import { evaluateOpeningHours } from "../utils/openingHours";
import {
  SYNTHETIC_ACCESSIBILITY_SUMMARIES,
  SYNTHETIC_DATA_STATUS,
  SYNTHETIC_HEALTH_STATUS,
  SYNTHETIC_INSPECTION_HISTORIES,
  SYNTHETIC_INSPECTION_SUMMARIES,
  SYNTHETIC_PLACES,
} from "../mocks/data";
import {
  AVAILABILITY_CATEGORIES,
  DISTANCE_CAVEAT,
  DISTANCE_UNIT,
  INSPECTION_DISCLAIMER,
  TRANSPORTATION_MODES,
  eligibleParking,
  type AvailabilityCategory,
  type CategoryAvailability,
  type AccessibilityQueryParams,
  type AccessibilitySummary,
  type DataStatusResponse,
  type HealthStatusResponse,
  type InspectionHistoryResult,
  type InspectionSummary,
  type PlaceDetailSummary,
  type PlaceRecord,
  type PlaceSearchRecord,
  type SearchPlacesParams,
  type SearchResult,
} from "../types";
import type { ApiRequestOptions, PlacesApiClient } from "./client";
import { ApiClientError } from "./errors";

export const SIMULATED_ERROR_PLACE_ID = "sal_syn_error_500";
export const SIMULATED_ERROR_QUERY = "__error__";

function assertNotAborted(signal?: AbortSignal): void {
  if (signal?.aborted) {
    throw new DOMException("Request was aborted.", "AbortError");
  }
}

function normalizeText(value: string): string {
  return value.normalize("NFKC").trim().replace(/\s+/gu, " ").toLowerCase();
}

function validateNumber(
  field: string,
  value: number | null | undefined,
  min: number,
  max = Infinity,
  integer = false,
): void {
  if (value != null && (
    !Number.isFinite(value) || value < min || value > max ||
    (integer && !Number.isSafeInteger(value))
  )) {
    throw invalidQuery(field, "out_of_range", `${field} must be a valid ${integer ? "integer" : "number"} in range.`);
  }
}

function invalidQuery(field: string, reason: string, message: string): ApiClientError {
  return new ApiClientError({
    code: "INVALID_QUERY_PARAMETERS",
    message,
    httpStatus: 422,
    details: [{ field, reason }],
  });
}

function compactSearchName(value: string): string {
  return value
    .normalize("NFKD")
    .replace(/[đĐ]/gu, "d")
    .replace(/\p{M}+/gu, "")
    .toLowerCase()
    .replace(/[\s'’`\-&]+/gu, "");
}

function matchesPlace(place: PlaceRecord, params: SearchPlacesParams): boolean {
  const keyword = normalizeText(params.keyword ?? "");
  const compactKeyword = compactSearchName(params.keyword ?? "");
  if (
    keyword &&
    ![place.name, place.cuisine, place.address, place.category]
      .some((field) => field && normalizeText(field).includes(keyword)) &&
    !(compactKeyword.length >= 2 && compactSearchName(place.name).includes(compactKeyword))
  ) {
    return false;
  }

  if (params.category && place.category !== params.category) {
    return false;
  }

  const requestedCuisine = normalizeText(params.cuisine ?? "");
  if (requestedCuisine) {
    const tokens = (place.cuisine ?? "").split(";").map(normalizeText);
    if (!tokens.includes(requestedCuisine)) {
      return false;
    }
  }

  if (
    params.max_price !== undefined &&
    params.max_price !== null
  ) {
    // Unknown prices must never pass a max_price filter.
    if (
      place.price === undefined ||
      place.price === null ||
      place.price > params.max_price
    ) {
      return false;
    }
  }

  if (params.open_now && evaluateOpeningHours(place.opening_hours).status !== "open") {
    return false;
  }

  return true;
}

function buildMissingFields(place: PlaceRecord): string[] {
  const optionalKeys: Array<keyof PlaceRecord> = [
    "cuisine",
    "address",
    "city",
    "zip_code",
    "latitude",
    "longitude",
    "price",
    "website",
    "opening_hours",
  ];
  return optionalKeys.filter(
    (key) => place[key] === null || place[key] === undefined || place[key] === "",
  );
}

function buildFallbackInspectionSummary(placeId: string): InspectionSummary {
  return {
    place_id: placeId,
    status: "unavailable",
    match_status: "unmatched",
    establishment_id: null,
    source: "Public Health - Seattle & King County",
    disclaimer: INSPECTION_DISCLAIMER,
    latest_inspection: null,
    message: "No matched King County inspection record is linked to this place.",
  };
}

function buildFallbackAccessibilitySummary(place: PlaceRecord): AccessibilitySummary {
  if (
    place.latitude === null ||
    place.latitude === undefined ||
    place.longitude === null ||
    place.longitude === undefined
  ) {
    return {
      place_id: place.place_id,
      status: "invalid_coordinates",
      radius_m: 500.0,
      distance_unit: DISTANCE_UNIT,
      distance_caveat: DISTANCE_CAVEAT,
      destination: null,
      mode: null,
      transit_stops: [],
      bicycle_parking: [],
      car_parking: [],
      message: "Destination coordinates are missing or invalid.",
    };
  }

  return {
    place_id: place.place_id,
    status: "empty",
    radius_m: 500.0,
    distance_unit: DISTANCE_UNIT,
    distance_caveat: DISTANCE_CAVEAT,
    destination: [place.latitude, place.longitude],
    mode: null,
    transit_stops: [],
    bicycle_parking: [],
    car_parking: [],
    source_availability: {
      transit: { status: "empty", record_count: 2, nearby_count: 0 },
      bicycle_parking: { status: "empty", record_count: 1, nearby_count: 0 },
      car_parking: { status: "empty", record_count: 5, nearby_count: 0 },
    },
    message: "No nearby facilities in synthetic fixture for this location.",
  };
}

export class MockPlacesApiClient implements PlacesApiClient {
  readonly mode = "mock" as const;

  async searchPlaces(
    params: SearchPlacesParams = {},
    options: ApiRequestOptions = {},
  ): Promise<SearchResult> {
    assertNotAborted(options.signal);

    if (params.keyword?.trim() === SIMULATED_ERROR_QUERY) {
      throw new ApiClientError({
        code: "SEARCH_BACKEND_ERROR",
        message: "Simulated API error triggered for offline error-state testing.",
        httpStatus: 503,
      });
    }

    const { origin_lat: lat, origin_lon: lon, max_distance_m: maxDistance } = params;
    validateNumber("origin_lat", lat, -90, 90);
    validateNumber("origin_lon", lon, -180, 180);
    validateNumber("max_price", params.max_price, 0);
    validateNumber("max_distance_m", maxDistance, 0, 50_000);
    validateNumber("facility_radius_m", params.facility_radius_m, 0, 5_000);
    validateNumber("limit", params.limit, 1, 200, true);
    validateNumber("offset", params.offset, 0, Infinity, true);
    if ((lat == null) !== (lon == null)) {
      throw invalidQuery(
        lat == null ? "origin_lat" : "origin_lon",
        "missing_origin_coordinate",
        "origin_lat and origin_lon must both be provided together.",
      );
    }
    if (maxDistance != null && lat == null) {
      throw invalidQuery("max_distance_m", "missing_origin", "max_distance_m requires an origin.");
    }
    const origin: [number, number] | undefined = lat != null && lon != null ? [lat, lon] : undefined;

    let filtered: PlaceSearchRecord[] = SYNTHETIC_PLACES.filter((place) =>
      matchesPlace(place, params),
    )
      .map((place) => ({
        ...place,
        distance_m: origin && place.latitude != null && place.longitude != null
          ? haversineMeters(...origin, place.latitude, place.longitude)
          : null,
      }))
      .filter(({ distance_m }) =>
        maxDistance == null || (distance_m != null && distance_m <= maxDistance),
      );
    if (params.required_facility && filtered.length > 0) {
      const checks = await Promise.all(
        filtered.map(async (place) => {
          const modeMap = {
            verified_parking: "driving",
            bicycle_parking: "cycling",
            transit: "transit",
          } as const;
          const acc = await this.getPlaceAccessibility(
            place.place_id,
            {
              mode: modeMap[params.required_facility!],
              radius_m: params.facility_radius_m ?? 500,
              include_restricted_parking: params.include_restricted_parking ?? true,
              include_unverified_parking: false,
              include_street_parking: false,
            },
            options,
          );
          if (params.required_facility === "verified_parking") return acc.car_parking.length > 0;
          if (params.required_facility === "bicycle_parking") return acc.bicycle_parking.length > 0;
          return acc.transit_stops.length > 0;
        }),
      );
      filtered = filtered.filter((_, index) => checks[index]);
    }
    if (origin) {
      filtered.sort((a, b) => (a.distance_m ?? Infinity) - (b.distance_m ?? Infinity));
    }

    const offset = params.offset ?? 0;
    const limit = params.limit ?? 50;
    const paged = filtered.slice(offset, offset + limit);

    return {
      status: paged.length > 0 ? "results" : "empty",
      places: paged,
      total_count: filtered.length,
      returned_count: paged.length,
      limit,
      offset,
      distance_unit: DISTANCE_UNIT,
      origin,
      distance_caveat: DISTANCE_CAVEAT,
      message:
        paged.length > 0
          ? undefined
          : "No synthetic places matched the current search criteria.",
    };
  }

  async getPlaceDetail(
    placeId: string,
    options: ApiRequestOptions = {},
  ): Promise<PlaceDetailSummary> {
    assertNotAborted(options.signal);

    if (placeId === SIMULATED_ERROR_PLACE_ID) {
      throw new ApiClientError({
        code: "UPSTREAM_UNAVAILABLE",
        message: "Simulated upstream failure while loading place details.",
        httpStatus: 503,
      });
    }

    const place = SYNTHETIC_PLACES.find((item) => item.place_id === placeId);
    if (!place) {
      throw new ApiClientError({
        code: "PLACE_NOT_FOUND",
        message: `Place '${placeId}' was not found in synthetic mock data.`,
        httpStatus: 404,
      });
    }

    const inspection_summary =
      SYNTHETIC_INSPECTION_SUMMARIES[placeId] ??
      buildFallbackInspectionSummary(placeId);
    const accessibility_summary =
      await this.getPlaceAccessibility(placeId, {}, options);

    return {
      place: { ...place, distance_m: null },
      inspection_summary,
      accessibility_summary,
      missing_fields: buildMissingFields(place),
      map_url:
        place.latitude !== null &&
        place.latitude !== undefined &&
        place.longitude !== null &&
        place.longitude !== undefined
          ? `https://www.openstreetmap.org/?mlat=${place.latitude}&mlon=${place.longitude}#map=17/${place.latitude}/${place.longitude}`
          : null,
      directions_url: null,
    };
  }

  async getPlaceInspections(
    placeId: string,
    options: ApiRequestOptions = {},
  ): Promise<InspectionHistoryResult> {
    assertNotAborted(options.signal);

    if (placeId === SIMULATED_ERROR_PLACE_ID) {
      throw new ApiClientError({
        code: "INSPECTION_SERVICE_ERROR",
        message: "Simulated failure fetching inspection history.",
        httpStatus: 503,
      });
    }

    const existing = SYNTHETIC_INSPECTION_HISTORIES[placeId];
    if (existing) {
      return {
        ...existing,
        latest_inspection: SYNTHETIC_INSPECTION_SUMMARIES[placeId]?.latest_inspection ?? null,
      };
    }

    const place = SYNTHETIC_PLACES.find((item) => item.place_id === placeId);
    if (!place) {
      throw new ApiClientError({
        code: "PLACE_NOT_FOUND",
        message: `Place '${placeId}' was not found.`,
        httpStatus: 404,
      });
    }

    return {
      place_id: placeId,
      status: "unavailable",
      match_status: "unmatched",
      establishment_id: null,
      source: "Public Health - Seattle & King County",
      disclaimer: INSPECTION_DISCLAIMER,
      inspections: [],
      latest_inspection: null,
      message: "No matched King County inspection record is linked to this place.",
    };
  }

  async getPlaceAccessibility(
    placeId: string,
    params: AccessibilityQueryParams = {},
    options: ApiRequestOptions = {},
  ): Promise<AccessibilitySummary> {
    assertNotAborted(options.signal);

    const { radius_m: radius = 500, mode: requestedMode } = params;
    validateNumber("radius_m", radius, 0, 5000);
    if (requestedMode && !TRANSPORTATION_MODES.includes(requestedMode)) {
      throw invalidQuery("mode", "unsupported_mode", "Travel mode is not supported.");
    }
    if (placeId === SIMULATED_ERROR_PLACE_ID) {
      throw new ApiClientError({
        code: "ACCESSIBILITY_SERVICE_ERROR",
        message: "Simulated failure fetching accessibility.",
        httpStatus: 503,
      });
    }
    const place = SYNTHETIC_PLACES.find((item) => item.place_id === placeId);
    if (!place) {
      throw new ApiClientError({
        code: "PLACE_NOT_FOUND",
        message: `Place '${placeId}' was not found.`,
        httpStatus: 404,
      });
    }

    const base = SYNTHETIC_ACCESSIBILITY_SUMMARIES[placeId] ?? buildFallbackAccessibilitySummary(place);
    const mode = requestedMode || null;
    if (base.status === "invalid_coordinates") return { ...base, radius_m: radius, mode };

    const modeCategory = {
      transit: "transit",
      cycling: "bicycle_parking",
      driving: "car_parking",
    } as const;
    const requestedCategory = mode && mode !== "walking" ? modeCategory[mode] : null;
    const sourceAvailability: Partial<Record<AvailabilityCategory, CategoryAvailability>> = {};
    const filter = <T extends { distance_m: number }>(category: AvailabilityCategory, items: T[]) => {
      const original = base.source_availability?.[category];
      if (original && (original.status === "error" || original.status === "not_loaded")) {
        sourceAvailability[category] = { ...original, nearby_count: 0 };
        return [];
      }
      const skipped = requestedCategory !== null && requestedCategory !== category;
      const nearby = skipped ? [] : items.filter((item) => item.distance_m <= radius);
      sourceAvailability[category] = {
        status: nearby.length > 0 ? "available" : "empty",
        record_count: original?.record_count ?? items.length,
        nearby_count: nearby.length,
        message: skipped ? `Source loaded but skipped for mode='${mode}'.` : undefined,
      };
      return nearby;
    };

    const transit_stops = filter("transit", base.transit_stops);
    const bicycle_parking = filter("bicycle_parking", base.bicycle_parking);
    const car_parking = filter("car_parking", base.car_parking.filter((facility) =>
      eligibleParking(facility, {
        restricted: params.include_restricted_parking ?? true,
        unverified: facility.facility_type === "street_parking"
          ? params.include_street_parking ?? params.include_unverified_parking ?? false
          : params.include_unverified_parking ?? false,
      }),
    ));
    const categoryStatuses = AVAILABILITY_CATEGORIES.map((category) => sourceAvailability[category]?.status);
    const activeStatus = requestedCategory ? sourceAvailability[requestedCategory]?.status : null;
    const status = base.status === "error" || base.status === "unavailable" ? base.status
      : categoryStatuses.includes("available") ? "available"
      : activeStatus === "error" ? "error"
      : activeStatus === "not_loaded" || categoryStatuses.every((item) => item === "not_loaded") ? "unavailable"
      : categoryStatuses.every((item) => item === "error") ? "error"
      : "empty";

    return {
      ...base,
      status,
      radius_m: radius,
      mode,
      transit_stops,
      bicycle_parking,
      car_parking,
      source_availability: sourceAvailability,
      message: status === "empty" ? "No eligible facilities matched the selected mode and radius."
        : status === "available" ? "Parking capacity and rates describe static snapshot information."
        : base.status === status ? base.message
        : "The requested transportation source could not be loaded in this fixture.",
    };
  }

  async getHealth(
    options: ApiRequestOptions = {},
  ): Promise<HealthStatusResponse> {
    assertNotAborted(options.signal);
    return SYNTHETIC_HEALTH_STATUS;
  }

  async getDataStatus(
    options: ApiRequestOptions = {},
  ): Promise<DataStatusResponse> {
    assertNotAborted(options.signal);
    return SYNTHETIC_DATA_STATUS;
  }
}
