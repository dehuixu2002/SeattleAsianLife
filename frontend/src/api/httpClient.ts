import type {
  AccessibilityQueryParams,
  AccessibilitySummary,
  DataStatusResponse,
  HealthStatusResponse,
  InspectionHistoryResult,
  PlaceDetailSummary,
  SearchPlacesParams,
  SearchResult,
} from "../types";
import { getRequiredFacilities, type ApiRequestOptions, type PlacesApiClient } from "./client";
import { normalizeApiBaseUrl } from "./config";
import { ApiClientError, isAbortError, isApiErrorEnvelope } from "./errors";
import {
  isAccessibilitySummary,
  isDataStatusResponse,
  isHealthResponse,
  isInspectionHistory,
  isPlaceDetailSummary,
  isSearchResult,
} from "./responseValidation";

export type FetchLike = typeof fetch;

function buildQueryString(
  entries: Record<string, string | number | boolean | null | undefined>,
): string {
  const searchParams = new URLSearchParams();
  for (const [key, value] of Object.entries(entries)) {
    if (value === undefined || value === null || value === "") {
      continue;
    }
    searchParams.set(key, String(value));
  }
  const encoded = searchParams.toString();
  return encoded ? `?${encoded}` : "";
}

export class HttpPlacesApiClient implements PlacesApiClient {
  readonly mode = "live" as const;
  private readonly apiBaseUrl: string;
  private readonly fetchImpl: FetchLike;

  constructor(
    apiBaseUrl: string,
    fetchImpl: FetchLike = (input, init) => globalThis.fetch(input, init),
  ) {
    this.apiBaseUrl = normalizeApiBaseUrl(apiBaseUrl);
    this.fetchImpl = fetchImpl;
  }

  private async requestJson<T>(
    path: string,
    validate: (value: unknown) => value is T,
    options: ApiRequestOptions = {},
    payload?: object,
  ): Promise<T> {
    const url = `${this.apiBaseUrl}${path}`;
    const fetchImpl = this.fetchImpl;
    let response: Response;
    try {
      response = await fetchImpl(url, {
        method: payload ? "POST" : "GET",
        headers: { Accept: "application/json", ...(payload ? { "Content-Type": "application/json" } : {}) },
        body: payload ? JSON.stringify(payload) : undefined,
        cache: "no-store",
        signal: options.signal,
      });
    } catch (error) {
      if (isAbortError(error) || options.signal?.aborted) throw error;
      throw new ApiClientError({
        code: "NETWORK_ERROR",
        message: "Could not reach the backend. Check the API URL and try again.",
      });
    }

    let body: unknown;
    try {
      body = await response.json();
    } catch (error) {
      if (isAbortError(error) || options.signal?.aborted) throw error;
      if (response.ok) {
        throw new ApiClientError({
          code: "INVALID_RESPONSE",
          message: "Backend response is not valid JSON.",
          httpStatus: response.status,
        });
      }
    }

    if (!response.ok) {
      if (isApiErrorEnvelope(body)) {
        throw new ApiClientError({ ...body.error, httpStatus: response.status });
      }
      throw new ApiClientError({
        code: `HTTP_${response.status}`,
        message: `Backend request failed with status ${response.status}.`,
        httpStatus: response.status,
      });
    }

    if (!validate(body)) {
      throw new ApiClientError({
        code: "INVALID_RESPONSE",
        message: "Backend response does not match the expected API fields.",
        httpStatus: response.status,
      });
    }
    return body;
  }

  async searchPlaces(
    params: SearchPlacesParams = {},
    options: ApiRequestOptions = {},
  ): Promise<SearchResult> {
    const requirements = getRequiredFacilities(params);
    const fields = {
      collection: params.collection,
      keyword: params.keyword?.trim(),
      category: params.category,
      cuisine: params.cuisine?.trim(),
      max_price: params.max_price,
      origin_lat: params.origin_lat,
      origin_lon: params.origin_lon,
      max_distance_m: params.max_distance_m,
      open_now: params.open_now ? true : undefined,
      required_facility: params.required_facility || undefined,
      free_parking: params.free_parking || undefined,
      facility_radius_m: requirements.length ? params.facility_radius_m : undefined,
      include_restricted_parking: requirements.includes("verified_parking")
        ? params.include_restricted_parking
        : undefined,
      limit: params.limit,
      offset: params.offset,
    };
    if (params.additional_facilities?.length || fields.keyword || fields.cuisine || fields.max_price != null || fields.origin_lat != null || fields.origin_lon != null) {
      const body: Record<string, unknown> = Object.fromEntries(Object.entries(fields).filter(([, v]) => v != null && v !== ""));
      if (params.additional_facilities?.length) body.additional_facilities = params.additional_facilities;
      return this.requestJson("/api/v1/places/search", isSearchResult, options, body);
    }
    return this.requestJson(`/api/v1/places${buildQueryString(fields)}`, isSearchResult, options);
  }

  async getPlaceDetail(
    placeId: string,
    options: ApiRequestOptions = {},
  ): Promise<PlaceDetailSummary> {
    return this.requestJson(
      `/api/v1/places/${encodeURIComponent(placeId)}`,
      isPlaceDetailSummary,
      options,
    );
  }

  async getPlaceInspections(
    placeId: string,
    options: ApiRequestOptions = {},
  ): Promise<InspectionHistoryResult> {
    return this.requestJson(
      `/api/v1/places/${encodeURIComponent(placeId)}/inspections`,
      isInspectionHistory,
      options,
    );
  }

  async getPlaceAccessibility(
    placeId: string,
    params: AccessibilityQueryParams = {},
    options: ApiRequestOptions = {},
  ): Promise<AccessibilitySummary> {
    const query = buildQueryString({
      mode: params.mode,
      radius_m: params.radius_m,
      include_restricted_parking: params.include_restricted_parking,
      include_street_parking: params.include_street_parking,
      include_unverified_parking: params.include_unverified_parking,
    });
    return this.requestJson(
      `/api/v1/places/${encodeURIComponent(placeId)}/accessibility${query}`,
      isAccessibilitySummary,
      options,
    );
  }

  async getHealth(
    options: ApiRequestOptions = {},
  ): Promise<HealthStatusResponse> {
    return this.requestJson("/api/v1/health", isHealthResponse, options);
  }

  async getDataStatus(
    options: ApiRequestOptions = {},
  ): Promise<DataStatusResponse> {
    return this.requestJson(
      "/api/v1/data-status",
      isDataStatusResponse,
      options,
    );
  }
}
