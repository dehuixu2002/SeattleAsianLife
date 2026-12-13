import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPlacesApiClient, type PlacesApiClient } from "./api";
import { AccessibilitySummaryPlaceholder } from "./components/accessibility/AccessibilitySummaryPlaceholder";
import { DemoModeBanner } from "./components/common/DemoModeBanner";
import { PlaceDetailPlaceholder } from "./components/details/PlaceDetailPlaceholder";
import { InspectionHistoryPlaceholder } from "./components/inspections/InspectionHistoryPlaceholder";
import { MapViewPlaceholder } from "./components/map/MapViewPlaceholder";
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
  demo?: boolean;
}

export function App({ apiClient, demo }: AppProps) {
  const client = useMemo(
    () => apiClient ?? createPlacesApiClient(),
    [apiClient],
  );

  const [filtersOpen, setFiltersOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [locationMessage, setLocationMessage] = useState("");
  const locationRequest = useRef(0);
  const [selectedPlaceId, setSelectedPlaceId] = useState<string | null>(null);
  const [selectedFacilityId, setSelectedFacilityId] = useState<string | null>(
    null,
  );
  const [parkingVisibility, setParkingVisibility] =
    useState<ParkingLayerVisibility>(DEFAULT_PARKING_LAYER_VISIBILITY);

  const { categories, params, setParams, searchState, runSearch, goToPage, resetSearch } =
    usePlaceSearch(client, { initialParams: { limit: 200 } });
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
  const { dataStatusState } = useDataStatus(client);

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
    if (placeId !== null) setDetailsOpen(true);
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
    locationRequest.current++;
    setLocationMessage("");
    setSelectedPlaceId(null);
    setSelectedFacilityId(null);
    setAccessibilityParams({});
    setParkingVisibility(DEFAULT_PARKING_LAYER_VISIBILITY);
    resetSearch();
  };

  const handleSelectOrigin = (lat: number, lon: number) => {
    locationRequest.current++;
    setLocationMessage("");
    setFiltersOpen(true);
    const nextParams = { ...params, origin_lat: lat, origin_lon: lon, offset: 0 };
    setParams(nextParams);
    void runSearch(nextParams);
  };

  const latestOriginHandler = useRef(handleSelectOrigin);
  latestOriginHandler.current = handleSelectOrigin;

  const locate = () => {
    if (!navigator.geolocation) {
      setLocationMessage("Location is unavailable. Pick a spot on the map or use a UW landmark.");
      return;
    }
    const request = ++locationRequest.current;
    setLocationMessage("Getting your location...");
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        if (request === locationRequest.current) latestOriginHandler.current(coords.latitude, coords.longitude);
      },
      () => {
        if (request === locationRequest.current) {
          setLocationMessage("Could not get your location. Pick a spot on the map or use a UW landmark.");
        }
      },
      { timeout: 8000 },
    );
  };

  const originCoords: [number, number] | null =
    params.origin_lat != null && params.origin_lon != null
      ? [params.origin_lat, params.origin_lon]
      : null;

  return (
    <div className="sal-shell">
      <header className="sal-header sal-header--uw">
        <div>
          <p className="sal-eyebrow">UW Seattle · University District</p>
          <h1>Seattle Asian Life</h1>
          <p className="sal-subtitle">
            Explore places near campus · Food safety &amp; transit/parking discovery
          </p>
        </div>
        <svg className="sal-postcard" viewBox="0 0 560 205" aria-hidden="true" focusable="false">
          <defs>
            <pattern id="sal-dots" width="8" height="8" patternUnits="userSpaceOnUse">
              <circle cx="2" cy="2" r="1" fill="#cfb0e9" />
            </pattern>
          </defs>
          <circle cx="298" cy="83" r="66" fill="#edc88a" />
          <circle cx="298" cy="83" r="59" fill="url(#sal-dots)" />
          <path d="m5 148 80-48 26 13 78-62 58 45 28-11 83 48 53-32 85 47" fill="#9772ad" />
          <path d="m158 76 31-25 27 21-21-6-6 6-8-8z" fill="#f6e4dc" />
          <path
            d="M0 158h75v-22h14v-16h18v38h17v-37h22v37h33v-18h20v18h27v-22h18v22h77v-28h29v28h18v-52h23v52h16v-35h28v35h30v-23h22v23h73v38H0z"
            fill="#64477e"
          />
          <g stroke="#30203e" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
            <path d="m272 166 13-99h7l15 99h-6l-12-60-10 60z" fill="#d4b6df" />
            <path d="m265 62 22-9 2-26 2 26 23 9-9 8h-30z" fill="#eed7a2" />
            <path d="M263 63q26 6 52 0m-38 9h25" fill="none" />
            <path d="M1 173q130-9 257 0t300-1" fill="none" stroke="#c7a3d5" />
          </g>
          <g
            transform="translate(50 107) rotate(-7 48 44)"
            stroke="#382244"
            strokeWidth="3"
            strokeLinejoin="round"
            strokeLinecap="round"
          >
            <path d="m57 34 40-51m-29 53 43-46" stroke="#f4ce91" strokeWidth="4" />
            <path d="M3 38q7 43 50 45 37-2 46-45z" fill="#e9a4a9" />
            <ellipse cx="51" cy="38" rx="48" ry="9" fill="#f8d899" />
            <path d="M21 39q9-12 17-4t18 0 18 0m-61 15q36 15 76 0" fill="none" />
            <path d="M24 17q-7-7 0-15m14 13q-8-7-1-15" fill="none" stroke="#ffe8c7" />
          </g>
          <g
            transform="translate(400 125) rotate(4)"
            stroke="#eed6aa"
            strokeWidth="3.6"
            strokeLinecap="round"
            strokeLinejoin="round"
            fill="none"
          >
            <circle cx="0" cy="37" r="20" />
            <circle cx="76" cy="37" r="20" />
            <path d="m0 37 22-32 17 32H0l19-28 42-2-22 30m37 0L58-6h12m-50 12-4-9m-9 0h16" />
          </g>
        </svg>
      </header>

      <main className="sal-explorer">
        <div className="sal-map-layout">
          {searchState.status === "error" && (
            <p role="alert" className="sal-alert">{searchState.error?.message ?? "Search failed."}</p>
          )}
          {searchState.status === "loading" && <p role="status">Loading places...</p>}
          {searchState.status === "success" && searchState.data?.total_count === 0 && (
            <p role="status">No places matched your filters.</p>
          )}
          <MapViewPlaceholder
            searchResult={searchState.data}
            selectedPlaceId={activePlaceId}
            selectedFacilityId={activeFacilityId}
            accessibilityState={accessibilityState}
            visibleFacilities={visibleFacilities}
            parkingVisibility={parkingVisibility}
            activeMode={accessibilityParams.mode ?? ""}
            originCoords={originCoords}
            onSelectPlace={handleSelectPlace}
            onSelectFacility={handleSelectFacility}
            onLocate={locate}
            locationMessage={locationMessage}
            onSelectOrigin={handleSelectOrigin}
          />

          {searchState.data && searchState.data.total_count > 200 && (
            <nav className="sal-actions" aria-label="Map results pagination">
              <button className="sal-btn" type="button" disabled={!searchState.data.offset}
                onClick={() => goToPage(Math.max(0, (searchState.data?.offset ?? 0) - 200))}>Previous places</button>
              <button className="sal-btn" type="button"
                disabled={(searchState.data.offset ?? 0) + 200 >= searchState.data.total_count}
                onClick={() => goToPage((searchState.data?.offset ?? 0) + 200)}>Next places</button>
            </nav>
          )}

        </div>

        <button type="button" className="sal-btn sal-panel-toggle sal-reopen-detail"
          onClick={() => setDetailsOpen(!detailsOpen)} aria-expanded={detailsOpen} aria-controls="sal-details">
          {detailsOpen ? "Hide details" : "Show details"}
        </button>
        <button type="button" className="sal-btn sal-panel-toggle sal-filter-toggle"
          onClick={() => setFiltersOpen(!filtersOpen)} aria-expanded={filtersOpen} aria-controls="sal-filters">
          {filtersOpen ? "Close filters" : "Show filters"}
        </button>
        <aside id="sal-filters" className="sal-drawer sal-drawer--filters" hidden={!filtersOpen}
          aria-label="Filters">
          <div className="sal-drawer-header">
            <h2>Filter places and transportation</h2>
          </div>
          <SearchFilterBar
            categories={categories}
            hasSelectedPlace={activePlaceId !== null}
            params={params}
            accessibilityParams={accessibilityParams}
            isLoading={searchState.status === "loading"}
            parkingVisibility={parkingVisibility}
            onParamsChange={(next) => {
              if (params.origin_lat !== next.origin_lat || params.origin_lon !== next.origin_lon) {
                locationRequest.current++;
                setLocationMessage("");
              }
              setParams(next);
            }}
            onAccessibilityParamsChange={setAccessibilityParams}
            onParkingVisibilityChange={setParkingVisibility}
            onSubmit={() => void runSearch()}
            onReset={handleReset}
          />
        </aside>

        <aside id="sal-details" className="sal-drawer sal-drawer--details" hidden={!detailsOpen}
          aria-label="Selected place">
          <div className="sal-drawer-header">
            <h2>Explore this place</h2>
          </div>
          {!activePlaceId ? <p>Choose a place on the map to see its details.</p> : <>
          <PlaceDetailPlaceholder
            selectedPlaceId={activePlaceId}
            detailState={detailState}
            distanceMeters={searchState.data?.places.find((place) => place.place_id === activePlaceId)?.distance_m}
            hasStartingPoint={originCoords !== null}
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

          <InspectionHistoryPlaceholder
            selectedPlaceId={activePlaceId}
            inspectionState={inspectionState}
          />

          </>}
        </aside>
      </main>
      <footer className="sal-footer">
        <DemoModeBanner
          apiMode={client.mode}
          demo={demo}
          dataStatusState={dataStatusState}
        />
      </footer>
    </div>
  );
}

export default App;
