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
import type { ApiRequestOptions, PlacesApiClient } from "./client";
import { ApiClientError, isApiErrorEnvelope } from "./errors";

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

  constructor(apiBaseUrl: string, fetchImpl: FetchLike = globalThis.fetch) {
    this.apiBaseUrl = apiBaseUrl.replace(/\/+$/, "");
    this.fetchImpl = fetchImpl;
  }

  private async requestJson<T>(
    path: string,
    options: ApiRequestOptions = {},
  ): Promise<T> {
    const url = `${this.apiBaseUrl}${path}`;
    const response = await this.fetchImpl(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
      },
      signal: options.signal,
    });

    if (!response.ok) {
      let body: unknown = null;
      try {
        body = await response.json();
      } catch {
        body = null;
      }
      if (isApiErrorEnvelope(body)) {
        throw new ApiClientError({
          ...body.error,
          httpStatus: response.status,
        });
      }
      throw new ApiClientError({
        code: `HTTP_${response.status}`,
        message: `Backend request failed with status ${response.status}.`,
        httpStatus: response.status,
      });
    }

    return (await response.json()) as T;
  }

  async searchPlaces(
    params: SearchPlacesParams = {},
    options: ApiRequestOptions = {},
  ): Promise<SearchResult> {
    const query = buildQueryString({
      keyword: params.keyword?.trim(),
      category: params.category,
      cuisine: params.cuisine?.trim(),
      max_price: params.max_price,
      origin_lat: params.origin_lat,
      origin_lon: params.origin_lon,
      max_distance_m: params.max_distance_m,
      limit: params.limit,
      offset: params.offset,
    });
    return this.requestJson<SearchResult>(`/api/v1/places${query}`, options);
  }

  async getPlaceDetail(
    placeId: string,
    options: ApiRequestOptions = {},
  ): Promise<PlaceDetailSummary> {
    return this.requestJson<PlaceDetailSummary>(
      `/api/v1/places/${encodeURIComponent(placeId)}`,
      options,
    );
  }

  async getPlaceInspections(
    placeId: string,
    options: ApiRequestOptions = {},
  ): Promise<InspectionHistoryResult> {
    return this.requestJson<InspectionHistoryResult>(
      `/api/v1/places/${encodeURIComponent(placeId)}/inspections`,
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
      include_unverified_parking: params.include_unverified_parking,
    });
    return this.requestJson<AccessibilitySummary>(
      `/api/v1/places/${encodeURIComponent(placeId)}/accessibility${query}`,
      options,
    );
  }

  async getHealth(
    options: ApiRequestOptions = {},
  ): Promise<HealthStatusResponse> {
    return this.requestJson<HealthStatusResponse>("/api/v1/health", options);
  }

  async getDataStatus(
    options: ApiRequestOptions = {},
  ): Promise<DataStatusResponse> {
    return this.requestJson<DataStatusResponse>(
      "/api/v1/data-status",
      options,
    );
  }
}
