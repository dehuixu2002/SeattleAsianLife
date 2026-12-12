import type {
  AccessibilityQueryParams,
  AccessibilitySummary,
  AiSearchRequest,
  AiSearchResponse,
  DataStatusResponse,
  HealthStatusResponse,
  InspectionHistoryResult,
  PlaceDetailSummary,
  SearchPlacesParams,
  SearchResult,
} from "../types";
import type { ApiClientMode } from "./config";

export interface ApiRequestOptions {
  signal?: AbortSignal;
}

export interface PlacesApiClient {
  readonly mode: ApiClientMode;
  searchPlaces(
    params?: SearchPlacesParams,
    options?: ApiRequestOptions,
  ): Promise<SearchResult>;
  getPlaceDetail(
    placeId: string,
    options?: ApiRequestOptions,
  ): Promise<PlaceDetailSummary>;
  getPlaceInspections(
    placeId: string,
    options?: ApiRequestOptions,
  ): Promise<InspectionHistoryResult>;
  getPlaceAccessibility(
    placeId: string,
    params?: AccessibilityQueryParams,
    options?: ApiRequestOptions,
  ): Promise<AccessibilitySummary>;
  getHealth(options?: ApiRequestOptions): Promise<HealthStatusResponse>;
  getDataStatus(options?: ApiRequestOptions): Promise<DataStatusResponse>;
  aiSearch?(
    request: AiSearchRequest,
    options?: ApiRequestOptions,
  ): Promise<AiSearchResponse>;
}
