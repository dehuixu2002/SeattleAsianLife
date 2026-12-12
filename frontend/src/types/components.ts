import type { GeolocationState } from "../hooks/useGeolocationOrigin";
import type { AccessibilityQueryParams, AccessibilitySummary, ParkingLayerVisibility } from "./accessibility";
import type { AsyncState, TransportationMode } from "./common";
import type { InspectionHistoryResult } from "./inspections";
import type { PlaceDetailSummary, SearchPlacesParams, SearchResult } from "./places";
import type { VisibleFacilities } from "./parkingPolicy";
import type { DataStatusResponse } from "./system";

/** Shared component props for David's shell/search/results components. */
export interface DemoModeBannerProps {
  apiMode: "mock" | "live";
  dataStatusState: AsyncState<DataStatusResponse>;
  onRefreshStatus?: () => void;
}

export type OriginSource = "none" | "preset" | "map" | "device";

export interface SearchFilterBarProps {
  params: SearchPlacesParams;
  accessibilityParams: AccessibilityQueryParams;
  isLoading: boolean;
  parkingVisibility: ParkingLayerVisibility;
  originSource?: OriginSource;
  geolocationState?: GeolocationState;
  onParamsChange: (next: SearchPlacesParams) => void;
  onAccessibilityParamsChange: (next: AccessibilityQueryParams) => void;
  onParkingVisibilityChange: (next: ParkingLayerVisibility) => void;
  onOriginChange?: (
    nextParams: SearchPlacesParams,
    source: OriginSource,
  ) => void;
  onLocateMe?: () => void;
  onUseUwCampus?: () => void;
  onSubmit: () => void;
  onReset: () => void;
}

export interface SearchResultsListProps {
  searchState: AsyncState<SearchResult>;
  selectedPlaceId: string | null;
  onSelectPlace: (placeId: string | null) => void;
  onPageChange: (offset: number) => void;
}

/**
 * Shared component props for Johnson's (`xinyz62`) feature panels.
 * Branch `feature/web-foundation` provides minimal typed placeholders only;
 * Johnson implements full Leaflet map and detail UI on `feature/ui`.
 */
export interface MapViewPlaceholderProps {
  searchResult: SearchResult | null;
  selectedPlaceId: string | null;
  selectedFacilityId: string | null;
  accessibilityState: AsyncState<AccessibilitySummary>;
  visibleFacilities: VisibleFacilities;
  parkingVisibility: ParkingLayerVisibility;
  activeMode: TransportationMode | "";
  originCoords?: [number, number] | null;
  originSource?: OriginSource;
  originLabel?: string | null;
  onSelectPlace: (placeId: string | null) => void;
  onSelectFacility: (facilityId: string | null) => void;
  onSelectOrigin?: (lat: number, lon: number) => void;
}

export interface PlaceDetailPlaceholderProps {
  selectedPlaceId: string | null;
  detailState: AsyncState<PlaceDetailSummary>;
}

export interface InspectionHistoryPlaceholderProps {
  selectedPlaceId: string | null;
  inspectionState: AsyncState<InspectionHistoryResult>;
}

export interface AccessibilitySummaryPlaceholderProps {
  onReload: () => void;
  selectedPlaceId: string | null;
  accessibilityState: AsyncState<AccessibilitySummary>;
  visibleFacilities: VisibleFacilities;
  selectedFacilityId: string | null;
  parkingVisibility: ParkingLayerVisibility;
  onSelectFacility: (facilityId: string | null) => void;
}

export interface ParkingControlsPlaceholderProps {
  accessibilityState: AsyncState<AccessibilitySummary>;
  visibleFacilities: VisibleFacilities;
  selectedFacilityId: string | null;
  parkingVisibility: ParkingLayerVisibility;
  onParkingVisibilityChange: (next: ParkingLayerVisibility) => void;
  onSelectFacility: (facilityId: string | null) => void;
}
