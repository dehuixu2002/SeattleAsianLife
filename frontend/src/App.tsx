import { useLocalPlaceState } from "./hooks/useLocalPlaceState";
import { GuideIcon } from "./components/common/GuideIcon";
import { useCallback, useEffect, useMemo, useState } from "react";
import { createPlacesApiClient, type PlacesApiClient } from "./api";
import { NearbyFacilities } from "./components/accessibility/NearbyFacilities";
import { DataSources } from "./components/common/DataSources";
import { PlaceDetail } from "./components/details/PlaceDetail";
import { InspectionHistory } from "./components/inspections/InspectionHistory";
import { MapView } from "./components/map/MapView";
import { ParkingPanel } from "./components/parking/ParkingPanel";
import { SearchResultsList } from "./components/results/SearchResultsList";
import { AiSearchPreview } from "./components/search/AiSearchPreview";
import { SearchFilterBar } from "./components/search/SearchFilterBar";
import { DEFAULT_SEARCH_PARAMS, usePlaceAccessibility, usePlaceDetail, usePlaceSearch } from "./hooks";
import {
  DEFAULT_PARKING_LAYER_VISIBILITY,
  getVisibleFacilities,
  type AccessibilityQueryParams,
  type ParkingLayerVisibility,
  type SearchPlacesParams,
} from "./types";

export interface AppProps {
  demo?: boolean;
  apiClient?: PlacesApiClient;
}

const EXPLORER_PANELS = [
  ["results", "Places"], ["details", "Place details"],
] as const;
type ExplorerPanel = (typeof EXPLORER_PANELS)[number][0];

function focusPanel(panel: ExplorerPanel) {
  requestAnimationFrame(() => document.getElementById(`explorer-${panel}`)?.focus());
}

function focusNarrowPanel(panel: ExplorerPanel) {
  if (window.matchMedia?.("(max-width: 850px)").matches) {
    focusPanel(panel);
  }
}

export function App({ apiClient, demo = false }: AppProps) {
  const client = useMemo(
    () => apiClient ?? createPlacesApiClient(),
    [apiClient],
  );

  const [selectedPlaceId, setSelectedPlaceId] = useState<string | null>(null);
  const { favorites, recentPlaces, recordRecentPlace, toggleFavorite, clearLocalData } =
    useLocalPlaceState(demo || client.mode === "mock");
  const [keepSelection, setKeepSelection] = useState(false);
  const [panel, setPanel] = useState<ExplorerPanel>("results");
  const [showNearby, setShowNearby] = useState(false);
  const [selectedFacilityId, setSelectedFacilityId] = useState<string | null>(
    null,
  );
  const [parkingVisibility, setParkingVisibility] =
    useState<ParkingLayerVisibility>({ ...DEFAULT_PARKING_LAYER_VISIBILITY,
      showRestrictedCustomer: client.mode === "mock" || demo });

  const { params, setParams, searchState, runSearch, goToPage, resetSearch, retrySearch } =
    usePlaceSearch(client);
  const [accessibilityParams, setAccessibilityParams] =
    useState<AccessibilityQueryParams>({});

  const completedSearch = searchState.status === "success" &&
    (searchState.data?.status === "results" || searchState.data?.status === "empty");
  const placeExcluded = completedSearch && !keepSelection && selectedPlaceId !== null &&
    !searchState.data?.places.some((place) => place.place_id === selectedPlaceId);
  const activePlaceId = placeExcluded ? null : selectedPlaceId;
  const activePanel = activePlaceId ? panel : "results";

  const { detailState, inspectionState, reload: reloadDetail } = usePlaceDetail(client, activePlaceId);
  const selected = detailState.data?.place;
  useEffect(() => {
    if (selected && selected.place_id === activePlaceId) {
      const { place_id, name, category } = selected;
      recordRecentPlace({ place_id, name, category });
    }
  }, [activePlaceId, selected, recordRecentPlace]);
  const { accessibilityState, reload: reloadAccessibility } = usePlaceAccessibility(
    client, activePlaceId, {
      ...accessibilityParams,
      include_restricted_parking: parkingVisibility.showRestrictedCustomer,
      include_unverified_parking: parkingVisibility.showUnverified,
      include_street_parking: !!parkingVisibility.showCurb,
    },
  );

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
    if (placeExcluded) {
      setSelectedPlaceId(null);
      setSelectedFacilityId(null);
    }
    if (accessibilityState.status === "success" && selectedFacilityId !== activeFacilityId) {
      setSelectedFacilityId(null);
    }
  }, [placeExcluded, selectedFacilityId, activeFacilityId, accessibilityState.status]);

  const handleSelectPlace = (placeId: string | null) => {
    if (placeId !== null) setPanel("details");
    if (placeId !== null && placeId === activePlaceId) {
      reloadDetail();
      void reloadAccessibility();
      return;
    }
    setSelectedPlaceId(placeId);
    setSelectedFacilityId(null);
  };

  const handleSelectFacility = (facilityId: string | null) => {
    if (facilityId !== null && !isVisibleFacility(facilityId)) return;
    setSelectedFacilityId(facilityId);
    if (facilityId !== null) setShowNearby(true);
  };

  const [resetId, setResetId] = useState(0);
  const [aiFiltersActive, setAiFiltersActive] = useState(false);
  const [aiResetKey, setAiResetKey] = useState(0);
  const handleReset = () => {
    setResetId(id => id + 1);
    setAiFiltersActive(false);
    setPanel("results");
    setKeepSelection(false);
    setSelectedPlaceId(null);
    setSelectedFacilityId(null);
    setAccessibilityParams({});
    setParkingVisibility({ ...DEFAULT_PARKING_LAYER_VISIBILITY, showRestrictedCustomer: client.mode === "mock" || demo });
    setShowNearby(false);
    resetSearch();
  };

  const handleSelectOrigin = useCallback((lat: number, lon: number) => {
    setKeepSelection(false);
    const nextParams = { ...params, starts: undefined, origin_lat: lat, origin_lon: lon, offset: 0 };
    setParams(nextParams);
    void runSearch(nextParams);
  }, [params, runSearch, setParams]);

  const originCoords = searchState.data?.origin ?? null;
  function syncFacilities(filters: SearchPlacesParams) {
    const kind = filters.required_facility;
    if (!kind) return;
    const modes = { verified_parking: "driving", bicycle_parking: "cycling", transit: "transit" } as const;
    const multiple = !!filters.additional_facilities?.length;
    setAccessibilityParams({
      mode: multiple ? undefined : modes[kind],
      radius_m: filters.facility_radius_m ?? 500,
    });
    setParkingVisibility(prev => ({
      ...prev,
      ...(kind === "verified_parking" && {
        showPublicPermissive: true,
        showRestrictedCustomer: !!filters.include_restricted_parking,
      }),
      ...((multiple || kind !== "verified_parking") && { showTransitAndBike: true }),
    }));
  }

  return (
    <div className="sal-shell">
      <header className="sal-header sal-header--uw">
        <div>
          <p className="sal-eyebrow">UW Seattle · University District</p>
          <h1>Seattle Asian Life</h1>
          <p className="sal-subtitle">
            Find Seattle’s Asian restaurants, cafés, markets and cultural spots.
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

      {demo || client.mode === "mock" ? (
        <p className="sal-sample-notice" role="status">Sample data for demonstration only.</p>
      ) : null}

      <main className="sal-layout">
        <div className="sal-search-bar">
          <AiSearchPreview
            origin={params.origin_lat != null && params.origin_lon != null && !params.starts?.[1]
              ? [params.origin_lat, params.origin_lon] : null}
            key={`${resetId}-${aiResetKey}`} connected={!demo && client.mode === "live" &&
            document.getElementById("root")?.dataset.ai === "openrouter"} onApply={(filters) => {
            const next = { ...DEFAULT_SEARCH_PARAMS, ...filters };
            if (filters.required_facility) {
              next.facility_radius_m = accessibilityParams.radius_m ?? 500;
              syncFacilities(next);
            } else {
              setAccessibilityParams(prev => ({ radius_m: prev.radius_m }));
            }
            setSelectedPlaceId(null);
            setSelectedFacilityId(null);
            setShowNearby(false);
            setAiFiltersActive(true);
            setParams(next);
            setKeepSelection(false);
            setPanel("results");
            void runSearch(next);
            focusPanel("results");
          }} />
          <SearchFilterBar
            useSamplePrices={client.mode === "mock" || demo}
            params={params}
            accessibilityParams={accessibilityParams}
            isLoading={searchState.status === "loading"}
            onParamsChange={(next) => {
              if (
                aiFiltersActive &&
                !next.collection &&
                (next.category !== params.category ||
                  next.cuisine !== params.cuisine ||
                  next.max_price !== params.max_price ||
                  next.origin_lat !== params.origin_lat ||
                  next.origin_lon !== params.origin_lon ||
                  next.max_distance_m !== params.max_distance_m ||
                  next.open_now !== params.open_now ||
                  next.required_facility !== params.required_facility ||
                  next.additional_facilities !== params.additional_facilities ||
                  next.free_parking !== params.free_parking ||
                  next.include_restricted_parking !== params.include_restricted_parking ||
                  next.facility_radius_m !== params.facility_radius_m ||
                  next.starts !== params.starts)
              ) {
                setAiFiltersActive(false);
              }
              setParams(next);
            }}
            onAccessibilityParamsChange={setAccessibilityParams}
            onSubmit={(override) => {
              setKeepSelection(false);
              if (aiFiltersActive && (params.keyword?.trim() || override)) {
                const cleaned = override?.collection
                  ? { ...DEFAULT_SEARCH_PARAMS, collection: override.collection, offset: 0 }
                  : { ...DEFAULT_SEARCH_PARAMS, keyword: params.keyword ?? "", offset: 0 };
                setAiFiltersActive(false);
                setAiResetKey((key) => key + 1);
                setAccessibilityParams({});
                setParams(cleaned);
                void runSearch(cleaned);
              } else {
                syncFacilities(override ?? params);
                void runSearch(override);
              }
              setPanel("results");
              focusNarrowPanel("results");
            }}
            onReset={handleReset}
          />
        </div>
        <nav className="sal-explorer-navigation" aria-label="Browse places">
          {EXPLORER_PANELS.map(([id, label]) => (
            <button type="button" className="sal-btn" key={id}
              aria-controls={`explorer-${id}`} aria-pressed={activePanel === id}
              disabled={id === "details" && !activePlaceId}
              onClick={() => {
                setPanel(id);
                focusNarrowPanel(id);
              }}>
              {label}
            </button>
          ))}
        </nav>
        <MapView
          searchResult={searchState.data}
          selectedPlace={detailState.data?.place}
          selectedPlaceId={activePlaceId}
          selectedFacilityId={activeFacilityId}
          radiusM={accessibilityParams.radius_m ?? 500}
          visibleFacilities={visibleFacilities}
          showNearby={showNearby}
          showProviderCredits={!demo && client.mode === "live"}
          onToggleNearby={() => setShowNearby(!showNearby)}
          parkingVisibility={parkingVisibility}
          onParkingVisibilityChange={setParkingVisibility}
          originCoords={originCoords}
          onSelectPlace={handleSelectPlace}
          onSelectFacility={handleSelectFacility}
          onSelectOrigin={handleSelectOrigin}
        />
        <div className="sal-stack sal-explorer-sidebar">
          <div id="explorer-results" className="sal-explorer-panel"
            data-current={activePanel === "results"} tabIndex={-1}>
            {(favorites.length > 0 || recentPlaces.length > 0) && (
              <details className="sal-detail-disclosure sal-library">
                <summary>Saved ({favorites.length}) · Recent ({recentPlaces.length})</summary>
                {([["Saved on this device", favorites], ["Recently viewed", recentPlaces]] as const)
                  .map(([title, items]) => items.length > 0 && (
                    <div key={title}>
                      <strong>{title}</strong>
                      {items.map(item => (
                        <button type="button" key={item.place_id} onClick={() => {
                          setKeepSelection(true);
                          handleSelectPlace(item.place_id);
                          focusPanel("details");
                        }}>{item.name}</button>
                      ))}
                    </div>
                  ))}
                <button type="button" className="sal-btn" onClick={() => {
                  clearLocalData();
                  setKeepSelection(false);
                }}>
                  Clear saved and recent places
                </button>
              </details>
            )}
            <SearchResultsList
              key={resetId}
              searchState={searchState}
              onRetry={retrySearch}
              selectedPlaceId={activePlaceId}
              onSelectPlace={(placeId) => {
                handleSelectPlace(placeId);
                if (placeId !== null) focusPanel("details");
              }}
              onPageChange={(offset) => {
                setKeepSelection(true);
                goToPage(offset);
              }}
            />
          </div>
          <div id="explorer-details" className="sal-explorer-panel sal-stack"
            data-current={activePanel === "details"} tabIndex={-1}>
            {activePlaceId ? (
              <button type="button" className="sal-btn sal-back-results" onClick={() => {
                setPanel("results");
                focusPanel("results");
              }}>← Back to places</button>
            ) : null}
            <PlaceDetail
              key={activePlaceId}
              saved={favorites.some(item => item.place_id === activePlaceId)}
              onSave={toggleFavorite}
              selectedPlaceId={activePlaceId}
              detailState={detailState}
              onRetry={reloadDetail}
            />

            <details className="sal-detail-disclosure" key={`inspections-${activePlaceId}`}>
              <summary><GuideIcon name="inspection" />Food inspections</summary>
              <InspectionHistory
                selectedPlaceId={activePlaceId}
                inspectionState={inspectionState}
                onRetry={reloadDetail}
              />
            </details>

            <details className="sal-detail-disclosure" key={`travel-${activePlaceId}`} open={showNearby}>
              <summary><GuideIcon name="travel" />Transit, biking and parking</summary>
              <NearbyFacilities
                onReload={() => void reloadAccessibility()}
                showProviderCredits={!demo && client.mode === "live"}
                selectedPlaceId={activePlaceId}
                accessibilityState={accessibilityState}
                visibleFacilities={visibleFacilities}
                selectedFacilityId={activeFacilityId}
                parkingVisibility={parkingVisibility}
                onSelectFacility={handleSelectFacility}
              />
            </details>

            <ParkingPanel
              visibleFacilities={visibleFacilities}
              selectedFacilityId={activeFacilityId}
              onSelectFacility={handleSelectFacility}
            />
          </div>
        </div>
      </main>
      {!demo && client.mode === "live" ? <DataSources /> : null}
    </div>
  );
}

export default App;
