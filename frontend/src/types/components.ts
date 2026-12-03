import type { AccessibilitySummary, ParkingLayerVisibility } from "./accessibility";
import type { AsyncState, TransportationMode } from "./common";
import type { InspectionHistoryResult } from "./inspections";
import type { PlaceDetailSummary, SearchPlacesParams, SearchResult } from "./places";
import type { DataStatusResponse } from "./system";

/** Shared component props for David's shell/search/results components. */
export interface DemoModeBannerProps {
  apiMode: "mock" | "live";
  dataStatusState: AsyncState<DataStatusResponse>;
  onRefreshStatus?: () => void;
}

export interface SearchFilterBarProps {
  params: SearchPlacesParams;
  isLoading: boolean;
  parkingVisibility: ParkingLayerVisibility;
  onParamsChange: (next: SearchPlacesParams) => void;
  onParkingVisibilityChange: (next: ParkingLayerVisibility) => void;
  onSubmit: () => void;
  onReset: () => void;
}

export interface SearchResultsListProps {
  searchState: AsyncState<SearchResult>;
  selectedPlaceId: string | null;
  onSelectPlace: (placeId: string | null) => void;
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
  accessibility: AccessibilitySummary | null;
  parkingVisibility: ParkingLayerVisibility;
  activeMode: TransportationMode | "";
  onSelectPlace: (placeId: string | null) => void;
  onSelectFacility: (facilityId: string | null) => void;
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
  selectedPlaceId: string | null;
  accessibility: AccessibilitySummary | null;
  selectedFacilityId: string | null;
  parkingVisibility: ParkingLayerVisibility;
  onSelectFacility: (facilityId: string | null) => void;
}

export interface ParkingControlsPlaceholderProps {
  accessibility: AccessibilitySummary | null;
  selectedFacilityId: string | null;
  parkingVisibility: ParkingLayerVisibility;
  onParkingVisibilityChange: (next: ParkingLayerVisibility) => void;
  onSelectFacility: (facilityId: string | null) => void;
}
