import {
  SYNTHETIC_ACCESSIBILITY_SUMMARIES,
  SYNTHETIC_DATA_STATUS,
  SYNTHETIC_HEALTH_STATUS,
  SYNTHETIC_INSPECTION_HISTORIES,
  SYNTHETIC_INSPECTION_SUMMARIES,
  SYNTHETIC_PLACES,
} from "../mocks/data";
import {
  DISTANCE_CAVEAT,
  DISTANCE_UNIT,
  INSPECTION_DISCLAIMER,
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

function haversineMeters(
  lat1: number,
  lon1: number,
  lat2: number,
  lon2: number,
): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const earthRadiusMeters = 6371000;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(toRad(lat1)) *
      Math.cos(toRad(lat2)) *
      Math.sin(dLon / 2) *
      Math.sin(dLon / 2);
  return Math.round(
    2 * earthRadiusMeters * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a)) * 100,
  ) / 100;
}

function splitTokens(raw: string | null | undefined): string[] {
  if (!raw) {
    return [];
  }
  return raw
    .split(/[;,]+/)
    .map((token) => token.trim().toLowerCase())
    .filter(Boolean);
}

function matchesPlace(place: PlaceRecord, params: SearchPlacesParams): boolean {
  const keyword = params.keyword?.trim().toLowerCase() ?? "";
  if (keyword) {
    const haystack = [
      place.name,
      place.cuisine ?? "",
      place.address ?? "",
      place.city ?? "",
      place.category,
    ]
      .join(" ")
      .toLowerCase();
    if (!haystack.includes(keyword)) {
      return false;
    }
  }

  if (params.category && place.category !== params.category) {
    return false;
  }

  const requestedCuisine = params.cuisine?.trim().toLowerCase() ?? "";
  if (requestedCuisine) {
    const tokens = splitTokens(place.cuisine);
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

    const hasLat = params.origin_lat !== undefined && params.origin_lat !== null;
    const hasLon = params.origin_lon !== undefined && params.origin_lon !== null;
    if (hasLat !== hasLon) {
      return {
        status: "invalid_origin",
        places: [],
        total_count: 0,
        returned_count: 0,
        limit: params.limit ?? 50,
        offset: params.offset ?? 0,
        distance_unit: DISTANCE_UNIT,
        distance_caveat: DISTANCE_CAVEAT,
        message: "origin_lat and origin_lon must both be provided together.",
      };
    }

    if (
      hasLat &&
      hasLon &&
      (params.origin_lat! < -90 ||
        params.origin_lat! > 90 ||
        params.origin_lon! < -180 ||
        params.origin_lon! > 180)
    ) {
      return {
        status: "invalid_origin",
        places: [],
        total_count: 0,
        returned_count: 0,
        limit: params.limit ?? 50,
        offset: params.offset ?? 0,
        distance_unit: DISTANCE_UNIT,
        distance_caveat: DISTANCE_CAVEAT,
        message: "Origin coordinates are out of valid latitude/longitude bounds.",
      };
    }

    const filtered: PlaceSearchRecord[] = SYNTHETIC_PLACES.filter((place) =>
      matchesPlace(place, params),
    )
      .map((place) => {
        if (
          hasLat &&
          hasLon &&
          place.latitude !== null &&
          place.latitude !== undefined &&
          place.longitude !== null &&
          place.longitude !== undefined
        ) {
          return {
            ...place,
            distance_m: haversineMeters(
              params.origin_lat!,
              params.origin_lon!,
              place.latitude,
              place.longitude,
            ),
          };
        }
        return { ...place, distance_m: null };
      })
      .filter((record) => {
        if (
          params.max_distance_m !== undefined &&
          params.max_distance_m !== null
        ) {
          return (
            record.distance_m !== null &&
            record.distance_m !== undefined &&
            record.distance_m <= params.max_distance_m
          );
        }
        return true;
      });

    filtered.sort((a, b) => {
      if (
        a.distance_m !== null &&
        a.distance_m !== undefined &&
        b.distance_m !== null &&
        b.distance_m !== undefined
      ) {
        return a.distance_m - b.distance_m;
      }
      if (a.distance_m !== null && a.distance_m !== undefined) return -1;
      if (b.distance_m !== null && b.distance_m !== undefined) return 1;
      return a.name.localeCompare(b.name);
    });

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
      origin: hasLat && hasLon ? [params.origin_lat!, params.origin_lon!] : undefined,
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
      SYNTHETIC_ACCESSIBILITY_SUMMARIES[placeId] ??
      buildFallbackAccessibilitySummary(place);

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
      return existing;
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
      message: "No matched King County inspection record is linked to this place.",
    };
  }

  async getPlaceAccessibility(
    placeId: string,
    params: AccessibilityQueryParams = {},
    options: ApiRequestOptions = {},
  ): Promise<AccessibilitySummary> {
    assertNotAborted(options.signal);

    const place = SYNTHETIC_PLACES.find((item) => item.place_id === placeId);
    if (!place) {
      throw new ApiClientError({
        code: "PLACE_NOT_FOUND",
        message: `Place '${placeId}' was not found.`,
        httpStatus: 404,
      });
    }

    const base =
      SYNTHETIC_ACCESSIBILITY_SUMMARIES[placeId] ??
      buildFallbackAccessibilitySummary(place);

    const radius = params.radius_m ?? base.radius_m ?? 500.0;
    const includeUnverified = params.include_unverified_parking ?? false;
    const includeRestricted = params.include_restricted_parking ?? true;

    const withinRadius = <T extends { distance_m: number }>(items: T[]) =>
      items.filter((item) => item.distance_m <= radius);

    const mode = params.mode || null;
    const transit_stops =
      mode === "cycling" || mode === "driving"
        ? []
        : withinRadius(base.transit_stops);
    const bicycle_parking =
      mode === "transit" || mode === "driving"
        ? []
        : withinRadius(base.bicycle_parking);
    const car_parking =
      mode === "transit" || mode === "cycling"
        ? []
        : withinRadius(base.car_parking).filter((item) => {
            if (!includeUnverified && item.verification_status === "unverified") {
              return false;
            }
            if (
              !includeRestricted &&
              (item.access_status === "customers" ||
                item.access_status === "permit")
            ) {
              return false;
            }
            return true;
          });

    return {
      ...base,
      radius_m: radius,
      mode,
      transit_stops,
      bicycle_parking,
      car_parking,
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
