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
  type AiFacilityEvidence,
  type AiOriginId,
  type AiParsedFilters,
  type AiPreferenceMode,
  type AiRelaxationOption,
  type AiSearchRequest,
  type AiSearchResponse,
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
  return 2 * earthRadiusMeters * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0, 1 - a)));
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

function matchesPlace(place: PlaceRecord, params: SearchPlacesParams): boolean {
  const keyword = normalizeText(params.keyword ?? "");
  if (keyword && ![place.name, place.cuisine, place.address, place.category]
    .some((field) => field && normalizeText(field).includes(keyword))) {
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

    const filtered: PlaceSearchRecord[] = SYNTHETIC_PLACES.filter((place) =>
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
        unverified: params.include_unverified_parking ?? false,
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

  async aiSearch(
    request: AiSearchRequest,
    options: ApiRequestOptions = {},
  ): Promise<AiSearchResponse> {
    assertNotAborted(options.signal);
    const started = performance.now();
    const rawQuery = request.query.trim();
    const lower = rawQuery.toLowerCase();
    const isZh = /[\u4e00-\u9fff]/.test(rawQuery);
    const prev = request.previous_filters ?? null;

    const cuisineMap: Array<[RegExp, string]> = [
      [/寿司|sushi/, "sushi"],
      [/点心|早茶|dim[\s_-]*sum/, "dim_sum"],
      [/拉面|ramen/, "ramen"],
      [/河粉|pho\b/, "pho"],
      [/奶茶|boba|bubble[\s_-]*tea/, "bubble_tea"],
      [/火锅|hot[\s_-]*pot/, "hotpot"],
      [/面条|面|noodles?/, "noodles"],
      [/中餐|chinese/, "chinese"],
      [/日料|japanese/, "japanese"],
      [/韩餐|korean/, "korean"],
      [/泰餐|thai/, "thai"],
    ];
    let cuisine: string | null = prev?.cuisine ?? null;
    for (const [pattern, token] of cuisineMap) {
      if (pattern.test(lower)) {
        cuisine = token;
        break;
      }
    }

    let max_price: number | null = prev?.max_price ?? null;
    const priceMatch = rawQuery.match(/\$\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*(?:美元|刀|块)/i);
    if (priceMatch) {
      max_price = Number(priceMatch[1] ?? priceMatch[2]);
    }

    let max_distance_m: number | null = prev?.max_distance_m ?? null;
    const kmMatch = rawQuery.match(/(\d+(?:\.\d+)?)\s*(?:公里|km)\b/i);
    const mMatch = rawQuery.match(/(\d+(?:\.\d+)?)\s*(?:米|m)\b/i);
    if (kmMatch?.[1]) {
      max_distance_m = Math.min(50_000, Number(kmMatch[1]) * 1000);
    } else if (mMatch?.[1]) {
      max_distance_m = Math.min(50_000, Number(mMatch[1]));
    }

    let origin_id: AiOriginId = prev?.origin_id ?? request.origin_context.active_origin_id;
    if (/我附近|near\s*me|my\s*location/.test(lower)) {
      origin_id = "device_location";
    } else if (/uw|华大|red\s*square/.test(lower)) {
      origin_id = "uw-red-square";
    }

    let facility_preference: AiPreferenceMode | null = prev?.facility_preference ?? null;
    if (/自行车|单车|bike|bicycle|cycling/.test(lower)) {
      facility_preference = "cycling";
    } else if (/公交|轻轨|transit|bus|rail/.test(lower)) {
      facility_preference = "transit";
    } else if (/停车|车位|parking|driving/.test(lower)) {
      facility_preference = "driving";
    }

    const parsed_filters: AiParsedFilters = {
      keyword: prev?.keyword ?? null,
      category: prev?.category ?? null,
      cuisine,
      max_price,
      origin_id,
      max_distance_m: origin_id === "none" ? null : max_distance_m,
      facility_preference,
      accessibility_radius_m: prev?.accessibility_radius_m ?? 500,
    };

    const unverifiable_notices: string[] = [];
    if (/走路|步行|\d+\s*(?:分钟|min)/i.test(lower)) {
      unverifiable_notices.push(
        isZh
          ? "无法按步行/驾车分钟数筛选：当前仅支持直线米数距离。"
          : "Walking/travel minutes cannot be verified from straight-line distance.",
      );
    }
    if (/空车位|保证.*车位|free\s*parking|guaranteed/i.test(lower)) {
      unverifiable_notices.push(
        isZh
          ? "无法保证实时免费空车位：停车数据仅反映静态位置与政策。"
          : "Live free parking occupancy cannot be guaranteed from static inventory.",
      );
    }

    const resolveOrigin = (
      id: AiOriginId,
    ): { coords: [number, number] | null; label: string | null; needsLocation: boolean } => {
      if (id === "uw-red-square") {
        return { coords: [47.6559, -122.3095], label: "UW Red Square", needsLocation: false };
      }
      if (id === "uw-allen") {
        return { coords: [47.6533, -122.3059], label: "UW Paul G. Allen Center", needsLocation: false };
      }
      if (id === "uw-odegaard") {
        return { coords: [47.6564, -122.3104], label: "UW Odegaard Library", needsLocation: false };
      }
      if (id === "uw-hub") {
        return { coords: [47.6555, -122.3051], label: "UW HUB", needsLocation: false };
      }
      if (id === "device_location") {
        const exec = request.execution_origin;
        if (request.origin_context.has_device_location && exec?.device_lat != null && exec?.device_lon != null) {
          return {
            coords: [exec.device_lat, exec.device_lon],
            label: `My location (${exec.device_lat.toFixed(4)}, ${exec.device_lon.toFixed(4)})`,
            needsLocation: false,
          };
        }
        return { coords: null, label: "Current location (not set)", needsLocation: true };
      }
      if (id === "map_point") {
        const exec = request.execution_origin;
        if (request.origin_context.has_map_origin && exec?.map_lat != null && exec?.map_lon != null) {
          return {
            coords: [exec.map_lat, exec.map_lon],
            label: `Map point (${exec.map_lat.toFixed(4)}, ${exec.map_lon.toFixed(4)})`,
            needsLocation: false,
          };
        }
        return { coords: null, label: "Map point (not set)", needsLocation: true };
      }
      return { coords: null, label: null, needsLocation: false };
    };

    const resolved = resolveOrigin(parsed_filters.origin_id);
    if (resolved.needsLocation) {
      return {
        status: "needs_location",
        parsed_filters,
        search_result: null,
        explanation: isZh
          ? "你请求在「我附近」搜索，但尚未获取设备定位。请先点击 Locate me 或在地图上选点。"
          : "Near-me search requested without device location. Click Locate me or pick a point on the map.",
        facility_evidence: [],
        relaxations: [],
        warnings: [],
        unverifiable_notices,
        missing_location_options: ["locate_me", "pick_on_map"],
        origin_label: resolved.label,
        trace: {
          model: "mock-ai-parser",
          tools_called: [],
          tool_calls_used: 0,
          max_tool_calls: 8,
          duration_ms: performance.now() - started,
          error_type: null,
        },
        error_message: null,
      };
    }

    const search_result = await this.searchPlaces(
      {
        keyword: parsed_filters.keyword ?? undefined,
        category: parsed_filters.category ?? undefined,
        cuisine: parsed_filters.cuisine ?? undefined,
        max_price: parsed_filters.max_price ?? undefined,
        origin_lat: resolved.coords?.[0] ?? null,
        origin_lon: resolved.coords?.[1] ?? null,
        max_distance_m: parsed_filters.max_distance_m ?? undefined,
      },
      options,
    );

    const tools_called = ["search_places"];
    const facility_evidence: AiFacilityEvidence[] = [];
    if (parsed_filters.facility_preference && search_result.places.length > 0) {
      const top = search_result.places.slice(0, 3);
      const pref = parsed_filters.facility_preference;
      const summaries = await Promise.all(
        top.map((place) => {
          tools_called.push(`get_destination_accessibility:${place.place_id}`);
          return this.getPlaceAccessibility(
            place.place_id,
            {
              mode: pref,
              radius_m: parsed_filters.accessibility_radius_m,
              include_restricted_parking: request.include_restricted_parking,
              include_unverified_parking: request.include_unverified_parking,
            },
            options,
          );
        }),
      );
      top.forEach((place, idx) => {
        const acc = summaries[idx]!;
        const list =
          pref === "cycling"
            ? acc.bicycle_parking
            : pref === "transit"
              ? acc.transit_stops
              : acc.car_parking;
        const catKey =
          pref === "cycling"
            ? "bicycle_parking"
            : pref === "transit"
              ? "transit"
              : "car_parking";
        const catStatus = acc.source_availability?.[catKey]?.status ?? acc.status;
        const evidence_status =
          list.length > 0
            ? "confirmed"
            : catStatus === "not_loaded" || catStatus === "error" || acc.status === "error"
              ? "source_error"
              : "unknown";
        facility_evidence.push({
          place_id: place.place_id,
          place_name: place.name,
          preference: pref,
          evidence_status,
          matched_count: list.length,
          nearest_distance_m: list[0]?.distance_m ?? null,
          facility_names: list.slice(0, 3).map((item) => item.name),
          category_status: catStatus,
          summary:
            evidence_status === "confirmed"
              ? `Confirmed ${list.length} nearby facilities.`
              : evidence_status === "source_error"
                ? `Source unavailable (${catStatus}).`
                : "No matching facilities found nearby.",
          accessibility: acc,
        });
      });
    }

    const relaxations: AiRelaxationOption[] = [];
    if (search_result.total_count === 0) {
      if (parsed_filters.max_distance_m != null && parsed_filters.max_distance_m < 50_000) {
        const wider = Math.min(50_000, Math.max(parsed_filters.max_distance_m * 2, 2000));
        const res = await this.searchPlaces(
          {
            cuisine: parsed_filters.cuisine ?? undefined,
            max_price: parsed_filters.max_price ?? undefined,
            origin_lat: resolved.coords?.[0] ?? null,
            origin_lon: resolved.coords?.[1] ?? null,
            max_distance_m: wider,
          },
          options,
        );
        if (res.total_count > 0) {
          relaxations.push({
            id: "widen-radius",
            label: isZh
              ? `放宽搜索半径至 ${wider} m（可多找到 ${res.total_count} 家）`
              : `Widen radius to ${wider} m (+${res.total_count} places found)`,
            changed_field: "max_distance_m",
            extra_count: res.total_count,
            filters: { ...parsed_filters, max_distance_m: wider },
          });
        }
      }
      if (relaxations.length < 2 && parsed_filters.max_price != null) {
        const higher = Math.max(parsed_filters.max_price + 10, parsed_filters.max_price * 1.5);
        const res = await this.searchPlaces(
          {
            cuisine: parsed_filters.cuisine ?? undefined,
            max_price: higher,
            origin_lat: resolved.coords?.[0] ?? null,
            origin_lon: resolved.coords?.[1] ?? null,
            max_distance_m: parsed_filters.max_distance_m ?? undefined,
          },
          options,
        );
        if (res.total_count > 0) {
          relaxations.push({
            id: "raise-budget",
            label: isZh
              ? `放宽预算至 $${higher}（可多找到 ${res.total_count} 家）`
              : `Raise max price to $${higher} (+${res.total_count} places found)`,
            changed_field: "max_price",
            extra_count: res.total_count,
            filters: { ...parsed_filters, max_price: higher },
          });
        }
      }
    }

    return {
      status: search_result.total_count > 0 ? "ok" : "empty",
      parsed_filters,
      search_result,
      explanation:
        search_result.total_count > 0
          ? isZh
            ? `共找到 ${search_result.total_count} 家符合条件的地点。`
            : `Found ${search_result.total_count} matching places.`
          : isZh
            ? "未找到符合全部严格条件的地点，可选择下方单条件放宽备选。"
            : "Found 0 matching places under strict constraints.",
      facility_evidence,
      relaxations,
      warnings: [],
      unverifiable_notices,
      missing_location_options: [],
      origin_label: resolved.label,
      trace: {
        model: "mock-ai-parser",
        tools_called,
        tool_calls_used: tools_called.length,
        max_tool_calls: 8,
        duration_ms: performance.now() - started,
        error_type: null,
      },
      error_message: null,
    };
  }
}
