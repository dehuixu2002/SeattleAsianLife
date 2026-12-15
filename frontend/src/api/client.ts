import type {
  AccessibilityQueryParams,
  AccessibilitySummary,
  DataStatusResponse,
  HealthStatusResponse,
  InspectionHistoryResult,
  PlaceDetailSummary,
  RequiredFacility,
  SearchPlacesParams,
  SearchResult,
} from "../types";
import type { ApiClientMode } from "./config";

export interface ApiRequestOptions {
  signal?: AbortSignal;
}

/** Free parking implies verified parking even when no primary facility is selected. */
export function getRequiredFacilities(params: SearchPlacesParams): RequiredFacility[] {
  const kinds = new Set(params.additional_facilities);
  if (params.required_facility) kinds.add(params.required_facility);
  if (params.free_parking) kinds.add("verified_parking");
  return [...kinds];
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
}
