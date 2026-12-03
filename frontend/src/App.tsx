import { useCallback, useMemo, useState } from "react";
import { createPlacesApiClient, type PlacesApiClient } from "./api";
import { AccessibilitySummaryPlaceholder } from "./components/accessibility/AccessibilitySummaryPlaceholder";
import { DemoModeBanner } from "./components/common/DemoModeBanner";
import { PlaceDetailPlaceholder } from "./components/details/PlaceDetailPlaceholder";
import { InspectionHistoryPlaceholder } from "./components/inspections/InspectionHistoryPlaceholder";
import { MapViewPlaceholder } from "./components/map/MapViewPlaceholder";
import { ParkingControlsPlaceholder } from "./components/parking/ParkingControlsPlaceholder";
import { SearchResultsList } from "./components/results/SearchResultsList";
import { SearchFilterBar } from "./components/search/SearchFilterBar";
import { useDataStatus, usePlaceDetail, usePlaceSearch } from "./hooks";
import {
  DEFAULT_PARKING_LAYER_VISIBILITY,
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

  const { params, setParams, searchState, runSearch, resetSearch } =
    usePlaceSearch(client);
  const { detailState, inspectionState } = usePlaceDetail(
    client,
    selectedPlaceId,
  );
  const { dataStatusState, refresh: refreshDataStatus } = useDataStatus(client);

  const handleSelectPlace = useCallback((placeId: string | null) => {
    setSelectedPlaceId(placeId);
    setSelectedFacilityId(null);
  }, []);

  const handleReset = useCallback(() => {
    setSelectedPlaceId(null);
    setSelectedFacilityId(null);
    setParkingVisibility(DEFAULT_PARKING_LAYER_VISIBILITY);
    resetSearch();
  }, [resetSearch]);

  const activeAccessibility = detailState.data?.accessibility_summary ?? null;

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
        isLoading={searchState.status === "loading"}
        parkingVisibility={parkingVisibility}
        onParamsChange={setParams}
        onParkingVisibilityChange={setParkingVisibility}
        onSubmit={() => void runSearch()}
        onReset={handleReset}
      />

      <main className="sal-layout">
        <SearchResultsList
          searchState={searchState}
          selectedPlaceId={selectedPlaceId}
          onSelectPlace={handleSelectPlace}
        />

        <div className="sal-stack">
          <MapViewPlaceholder
            searchResult={searchState.data}
            selectedPlaceId={selectedPlaceId}
            selectedFacilityId={selectedFacilityId}
            accessibility={activeAccessibility}
            parkingVisibility={parkingVisibility}
            activeMode={params.mode ?? ""}
            onSelectPlace={handleSelectPlace}
            onSelectFacility={setSelectedFacilityId}
          />

          <PlaceDetailPlaceholder
            selectedPlaceId={selectedPlaceId}
            detailState={detailState}
          />

          <InspectionHistoryPlaceholder
            selectedPlaceId={selectedPlaceId}
            inspectionState={inspectionState}
          />

          <AccessibilitySummaryPlaceholder
            selectedPlaceId={selectedPlaceId}
            accessibility={activeAccessibility}
            selectedFacilityId={selectedFacilityId}
            parkingVisibility={parkingVisibility}
            onSelectFacility={setSelectedFacilityId}
          />

          <ParkingControlsPlaceholder
            accessibility={activeAccessibility}
            selectedFacilityId={selectedFacilityId}
            parkingVisibility={parkingVisibility}
            onParkingVisibilityChange={setParkingVisibility}
            onSelectFacility={setSelectedFacilityId}
          />
        </div>
      </main>
    </div>
  );
}

export default App;
