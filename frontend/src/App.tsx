import { useCallback, useEffect, useMemo, useState } from "react";
import { createPlacesApiClient, type PlacesApiClient } from "./api";
import { AccessibilitySummaryPlaceholder } from "./components/accessibility/AccessibilitySummaryPlaceholder";
import { DemoModeBanner } from "./components/common/DemoModeBanner";
import { PlaceDetailPlaceholder } from "./components/details/PlaceDetailPlaceholder";
import { InspectionHistoryPlaceholder } from "./components/inspections/InspectionHistoryPlaceholder";
import { MapViewPlaceholder } from "./components/map/MapViewPlaceholder";
import { ParkingControlsPlaceholder } from "./components/parking/ParkingControlsPlaceholder";
import { SearchResultsList } from "./components/results/SearchResultsList";
import { SearchFilterBar } from "./components/search/SearchFilterBar";
import { useDataStatus, usePlaceAccessibility, usePlaceDetail, usePlaceSearch } from "./hooks";
import {
  DEFAULT_PARKING_LAYER_VISIBILITY,
  getVisibleFacilities,
  type AccessibilityQueryParams,
  type ParkingLayerVisibility,
} from "./types";

export interface AppProps {
  apiClient?: PlacesApiClient;
}

export function App({ apiClient }: AppProps) {
  const client = useMemo(
    () => apiClient ?? createPlacesApiClient(),
    [apiClient],
  );

  const [selectedPlaceId, setSelectedPlaceId] = useState<string | null>(null);
  const [selectedFacilityId, setSelectedFacilityId] = useState<string | null>(
    null,
  );
  const [parkingVisibility, setParkingVisibility] =
    useState<ParkingLayerVisibility>(DEFAULT_PARKING_LAYER_VISIBILITY);

  const { params, setParams, searchState, runSearch, goToPage, resetSearch } =
    usePlaceSearch(client);
  const [accessibilityParams, setAccessibilityParams] =
    useState<AccessibilityQueryParams>({});

  const completedSearch = searchState.status === "success" &&
    (searchState.data?.status === "results" || searchState.data?.status === "empty");
  const placeExcluded = completedSearch && selectedPlaceId !== null &&
    !searchState.data?.places.some((place) => place.place_id === selectedPlaceId);
  const activePlaceId = placeExcluded ? null : selectedPlaceId;

  const { detailState, inspectionState, reload: reloadDetail } = usePlaceDetail(client, activePlaceId);
  const { accessibilityState, reload: reloadAccessibility } = usePlaceAccessibility(
    client, activePlaceId, {
      ...accessibilityParams,
      include_restricted_parking: parkingVisibility.showRestrictedCustomer,
      include_unverified_parking: parkingVisibility.showUnverified,
    },
  );
  const { dataStatusState, refresh: refreshDataStatus } = useDataStatus(client);

  const visibleFacilities = useMemo(
    () => getVisibleFacilities(accessibilityState.data, parkingVisibility),
    [accessibilityState.data, parkingVisibility],
  );
  const isVisibleFacility = useCallback(
    (id: string) => [
      visibleFacilities.transit, visibleFacilities.bicycleParking, visibleFacilities.carParking,
    ].some((group) => group.some((facility) => facility.facility_id === id)),
    [visibleFacilities],
  );
  const activeFacilityId =
    selectedFacilityId !== null && isVisibleFacility(selectedFacilityId) ? selectedFacilityId : null;

  useEffect(() => {
    if (placeExcluded) setSelectedPlaceId(null);
    if (selectedFacilityId !== activeFacilityId) setSelectedFacilityId(null);
  }, [placeExcluded, selectedFacilityId, activeFacilityId]);

  const handleSelectPlace = (placeId: string | null) => {
    if (placeId !== null && placeId === activePlaceId) {
      reloadDetail();
      void reloadAccessibility();
      return;
    }
    setSelectedPlaceId(placeId);
    setSelectedFacilityId(null);
  };

  const handleSelectFacility = (facilityId: string | null) => {
    if (facilityId === null || isVisibleFacility(facilityId)) setSelectedFacilityId(facilityId);
  };

  const handleReset = () => {
    setSelectedPlaceId(null);
    setSelectedFacilityId(null);
    setAccessibilityParams({});
    setParkingVisibility(DEFAULT_PARKING_LAYER_VISIBILITY);
    resetSearch();
  };

  return (
    <div className="sal-shell">
      <header className="sal-header">
        <div>
          <h1>SeattleAsianLife</h1>
          <p className="sal-subtitle">
            Architecture V2 Web Foundation · Places, Inspections &amp; Mobility
          </p>
        </div>
      </header>

      <DemoModeBanner
        apiMode={client.mode}
        dataStatusState={dataStatusState}
        onRefreshStatus={() => void refreshDataStatus()}
      />

      <SearchFilterBar
        params={params}
        accessibilityParams={accessibilityParams}
        isLoading={searchState.status === "loading"}
        parkingVisibility={parkingVisibility}
        onParamsChange={setParams}
        onAccessibilityParamsChange={setAccessibilityParams}
        onParkingVisibilityChange={setParkingVisibility}
        onSubmit={() => void runSearch()}
        onReset={handleReset}
      />

      <main className="sal-layout">
        <SearchResultsList
          searchState={searchState}
          selectedPlaceId={activePlaceId}
          onSelectPlace={handleSelectPlace}
          onPageChange={goToPage}
        />

        <div className="sal-stack">
          <MapViewPlaceholder
            searchResult={searchState.data}
            selectedPlaceId={activePlaceId}
            selectedFacilityId={activeFacilityId}
            accessibilityState={accessibilityState}
            visibleFacilities={visibleFacilities}
            parkingVisibility={parkingVisibility}
            activeMode={accessibilityParams.mode ?? ""}
            onSelectPlace={handleSelectPlace}
            onSelectFacility={handleSelectFacility}
          />

          <PlaceDetailPlaceholder
            selectedPlaceId={activePlaceId}
            detailState={detailState}
          />

          <InspectionHistoryPlaceholder
            selectedPlaceId={activePlaceId}
            inspectionState={inspectionState}
          />

          <AccessibilitySummaryPlaceholder
            onReload={() => void reloadAccessibility()}
            selectedPlaceId={activePlaceId}
            accessibilityState={accessibilityState}
            visibleFacilities={visibleFacilities}
            selectedFacilityId={activeFacilityId}
            parkingVisibility={parkingVisibility}
            onSelectFacility={handleSelectFacility}
          />

          <ParkingControlsPlaceholder
            accessibilityState={accessibilityState}
            visibleFacilities={visibleFacilities}
            selectedFacilityId={activeFacilityId}
            parkingVisibility={parkingVisibility}
            onParkingVisibilityChange={setParkingVisibility}
            onSelectFacility={handleSelectFacility}
          />
        </div>
      </main>
    </div>
  );
}

export default App;
