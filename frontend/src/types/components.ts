import type { AccessibilityQueryParams, AccessibilitySummary, ParkingLayerVisibility } from "./accessibility";
import type { AsyncState } from "./common";
import type { InspectionHistoryResult } from "./inspections";
import type { PlaceDetailSummary, PlaceSearchRecord, SearchPlacesParams, SearchResult } from "./places";
import type { VisibleFacilities } from "./parkingPolicy";

export interface SearchFilterBarProps {
  useSamplePrices?: boolean;
  params: SearchPlacesParams;
  accessibilityParams: AccessibilityQueryParams;
  isLoading: boolean;
  onParamsChange: (next: SearchPlacesParams) => void;
  onAccessibilityParamsChange: (next: AccessibilityQueryParams) => void;
  onSubmit: (override?: SearchPlacesParams) => void;
  onReset: () => void;
}

export interface SearchResultsListProps {
  searchState: AsyncState<SearchResult>;
  selectedPlaceId: string | null;
  onSelectPlace: (placeId: string | null) => void;
  onPageChange: (offset: number) => void;
  onRetry: () => void;
}

/** Place and facility selection shared by the map and results panels. */
export interface MapViewProps {
  searchResult: SearchResult | null;
  selectedPlace?: PlaceSearchRecord | null;
  selectedPlaceId: string | null;
  selectedFacilityId: string | null;
  radiusM: number;
  visibleFacilities: VisibleFacilities;
  showNearby: boolean;
  showProviderCredits?: boolean;
  onToggleNearby: () => void;
  parkingVisibility: ParkingLayerVisibility;
  onParkingVisibilityChange: (next: ParkingLayerVisibility) => void;
  originCoords?: [number, number] | null;
  onSelectPlace: (placeId: string | null) => void;
  onSelectFacility: (facilityId: string | null) => void;
  onSelectOrigin?: (lat: number, lon: number) => void;
}

export interface PlaceDetailProps {
  saved?: boolean;
  onSave?: (place: Pick<PlaceSearchRecord, "place_id" | "name" | "category">) => void;
  selectedPlaceId: string | null;
  detailState: AsyncState<PlaceDetailSummary>;
  onRetry: () => void;
}

export interface InspectionHistoryProps {
  selectedPlaceId: string | null;
  inspectionState: AsyncState<InspectionHistoryResult>;
  onRetry: () => void;
}

export interface NearbyFacilitiesProps {
  onReload: () => void;
  showProviderCredits?: boolean;
  selectedPlaceId: string | null;
  accessibilityState: AsyncState<AccessibilitySummary>;
  visibleFacilities: VisibleFacilities;
  selectedFacilityId: string | null;
  parkingVisibility: ParkingLayerVisibility;
  onSelectFacility: (facilityId: string | null) => void;
}

export interface ParkingPanelProps {
  visibleFacilities: VisibleFacilities;
  selectedFacilityId: string | null;
  onSelectFacility: (facilityId: string | null) => void;
}
