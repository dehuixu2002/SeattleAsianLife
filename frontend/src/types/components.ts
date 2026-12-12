import type { AccessibilityQueryParams, AccessibilitySummary, ParkingLayerVisibility } from "./accessibility";
import type { AsyncState } from "./common";
import type { InspectionHistoryResult } from "./inspections";
import type { PlaceDetailSummary, PlaceSearchRecord, SearchPlacesParams, SearchResult } from "./places";
import type { VisibleFacilities } from "./parkingPolicy";
import type { DataStatusResponse } from "./system";

/** Shared component props for David's shell/search/results components. */
export interface DemoModeBannerProps {
  apiMode: "mock" | "live";
  dataStatusState: AsyncState<DataStatusResponse>;
  onRefreshStatus?: () => void;
}

export interface SearchFilterBarProps {
  params: SearchPlacesParams;
  accessibilityParams: AccessibilityQueryParams;
  isLoading: boolean;
  parkingVisibility: ParkingLayerVisibility;
  onParamsChange: (next: SearchPlacesParams) => void;
  onAccessibilityParamsChange: (next: AccessibilityQueryParams) => void;
  onParkingVisibilityChange: (next: ParkingLayerVisibility) => void;
  onSubmit: () => void;
  onReset: () => void;
}

export interface SearchResultsListProps {
  searchState: AsyncState<SearchResult>;
  selectedPlaceId: string | null;
  onSelectPlace: (placeId: string | null) => void;
  onPageChange: (offset: number) => void;
}

/** Place and facility selection shared by the map and results panels. */
export interface MapViewProps {
  searchResult: SearchResult | null;
  selectedPlace?: PlaceSearchRecord | null;
  selectedPlaceId: string | null;
  selectedFacilityId: string | null;
  radiusM: number;
  visibleFacilities: VisibleFacilities;
  originCoords?: [number, number] | null;
  onSelectPlace: (placeId: string | null) => void;
  onSelectFacility: (facilityId: string | null) => void;
  onSelectOrigin?: (lat: number, lon: number) => void;
}

export interface PlaceDetailProps {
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
  parkingVisibility: ParkingLayerVisibility;
  onParkingVisibilityChange: (next: ParkingLayerVisibility) => void;
  onSelectFacility: (facilityId: string | null) => void;
}
