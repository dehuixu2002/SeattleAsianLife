import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPlacesApiClient, type PlacesApiClient } from "./api";
import { AccessibilitySummaryPlaceholder } from "./components/accessibility/AccessibilitySummaryPlaceholder";
import { DemoModeBanner } from "./components/common/DemoModeBanner";
import { PlaceDetailPlaceholder } from "./components/details/PlaceDetailPlaceholder";
import { InspectionHistoryPlaceholder } from "./components/inspections/InspectionHistoryPlaceholder";
import { MapViewPlaceholder } from "./components/map/MapViewPlaceholder";
import { ParkingControlsPlaceholder } from "./components/parking/ParkingControlsPlaceholder";
import { SearchResultsList } from "./components/results/SearchResultsList";
import { AiSearchPanel } from "./components/search/AiSearchPanel";
import { SearchFilterBar, UW_ORIGIN_PRESETS } from "./components/search/SearchFilterBar";
import {
  useAiSearch,
  useDataStatus,
  useGeolocationOrigin,
  usePlaceAccessibility,
  usePlaceDetail,
  usePlaceSearch,
} from "./hooks";
import {
  DEFAULT_PARKING_LAYER_VISIBILITY,
  getVisibleFacilities,
  type AccessibilityQueryParams,
  type AiOriginId,
  type AiParsedFilters,
  type AiRelaxationOption,
  type OriginSource,
  type ParkingLayerVisibility,
  type SearchPlacesParams,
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

  const {
    params,
    setParams,
    searchState,
    runSearch,
    applyExternalResult,
    goToPage,
    resetSearch,
  } = usePlaceSearch(client);
  const {
    aiState,
    submitAiSearch,
    updateDraftFilters,
    markRelaxationApplied,
    clearAiSearch,
  } = useAiSearch(client);
  const [accessibilityParams, setAccessibilityParams] =
    useState<AccessibilityQueryParams>({});
  const [originSource, setOriginSource] = useState<OriginSource>("none");
  const [deviceCoords, setDeviceCoords] = useState<[number, number] | null>(null);
  const [mapCoords, setMapCoords] = useState<[number, number] | null>(null);
  const {
    geolocationState,
    locate,
    cancelGeolocation,
    clearGeolocationStatus,
  } = useGeolocationOrigin();

  const latestParamsRef = useRef(params);
  latestParamsRef.current = params;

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
    clearGeolocationStatus();
    clearAiSearch();
    setOriginSource("none");
    setDeviceCoords(null);
    setMapCoords(null);
    setSelectedPlaceId(null);
    setSelectedFacilityId(null);
    setAccessibilityParams({});
    setParkingVisibility(DEFAULT_PARKING_LAYER_VISIBILITY);
    resetSearch();
  };

  const handleOriginChange = (
    nextParams: SearchPlacesParams,
    source: OriginSource,
  ) => {
    cancelGeolocation();
    setOriginSource(source);
    setParams(nextParams);
  };

  const handleSelectOrigin = (lat: number, lon: number) => {
    cancelGeolocation();
    setMapCoords([lat, lon]);
    setOriginSource("map");
    const nextParams = {
      ...latestParamsRef.current,
      origin_lat: lat,
      origin_lon: lon,
      offset: 0,
    };
    setParams(nextParams);
    void runSearch(nextParams);
  };

  const handleUseUwCampus = () => {
    cancelGeolocation();
    const uw = UW_ORIGIN_PRESETS[0];
    setOriginSource("preset");
    const nextParams = {
      ...latestParamsRef.current,
      origin_lat: uw.lat,
      origin_lon: uw.lon,
      offset: 0,
    };
    setParams(nextParams);
    void runSearch(nextParams);
  };

  const handleLocateMe = () => {
    locate((lat, lon) => {
      setDeviceCoords([lat, lon]);
      setOriginSource("device");
      const nextParams = {
        ...latestParamsRef.current,
        origin_lat: lat,
        origin_lon: lon,
        offset: 0,
      };
      setParams(nextParams);
      void runSearch(nextParams);
    });
  };

  const originCoords: [number, number] | null = useMemo(
    () =>
      params.origin_lat != null && params.origin_lon != null
        ? [params.origin_lat, params.origin_lon]
        : null,
    [params.origin_lat, params.origin_lon],
  );

  const originLabel = useMemo(() => {
    if (!originCoords) return null;
    if (originSource === "device") {
      return `My location (${originCoords[0].toFixed(4)}, ${originCoords[1].toFixed(4)})`;
    }
    const preset = UW_ORIGIN_PRESETS.find(
      (item) =>
        Math.abs(item.lat - originCoords[0]) < 1e-6 &&
        Math.abs(item.lon - originCoords[1]) < 1e-6,
    );
    if (preset) return preset.label;
    return `Map point (${originCoords[0].toFixed(4)}, ${originCoords[1].toFixed(4)})`;
  }, [originCoords, originSource]);

  const activeOriginId: AiOriginId = useMemo(() => {
    if (!originCoords) return "none";
    if (originSource === "device") return "device_location";
    if (originSource === "map") return "map_point";
    const preset = UW_ORIGIN_PRESETS.find(
      (item) =>
        Math.abs(item.lat - originCoords[0]) < 1e-6 &&
        Math.abs(item.lon - originCoords[1]) < 1e-6,
    );
    return (preset?.id as AiOriginId | undefined) ?? "map_point";
  }, [originCoords, originSource]);

  const mapAiFiltersToSearchState = useCallback(
    (filters: AiParsedFilters): {
      nextParams: SearchPlacesParams;
      nextOriginSource: OriginSource;
      nextAccessibility: AccessibilityQueryParams;
    } => {
      let origin_lat: number | null = null;
      let origin_lon: number | null = null;
      let nextOriginSource: OriginSource = "none";

      if (filters.origin_id === "device_location" && deviceCoords) {
        [origin_lat, origin_lon] = deviceCoords;
        nextOriginSource = "device";
      } else if (filters.origin_id === "map_point" && mapCoords) {
        [origin_lat, origin_lon] = mapCoords;
        nextOriginSource = "map";
      } else {
        const preset = UW_ORIGIN_PRESETS.find(
          (item) => item.id === filters.origin_id,
        );
        if (preset) {
          origin_lat = preset.lat;
          origin_lon = preset.lon;
          nextOriginSource = "preset";
        }
      }

      const nextParams: SearchPlacesParams = {
        ...latestParamsRef.current,
        keyword: filters.keyword ?? "",
        category: filters.category ?? "",
        cuisine: filters.cuisine ?? "",
        max_price: filters.max_price,
        origin_lat,
        origin_lon,
        max_distance_m:
          origin_lat !== null && origin_lon !== null
            ? filters.max_distance_m
            : null,
        offset: 0,
      };
      const nextAccessibility: AccessibilityQueryParams = {
        mode: filters.facility_preference ?? "",
        radius_m: filters.accessibility_radius_m,
      };
      return { nextParams, nextOriginSource, nextAccessibility };
    },
    [deviceCoords, mapCoords],
  );

  const handleAiSubmit = async (query: string) => {
    const response = await submitAiSearch(query, {
      originContext: {
        active_origin_id: activeOriginId,
        active_origin_label: originLabel,
        has_device_location: deviceCoords !== null,
        has_map_origin: mapCoords !== null,
      },
      executionOrigin: {
        device_lat: deviceCoords?.[0] ?? null,
        device_lon: deviceCoords?.[1] ?? null,
        map_lat: mapCoords?.[0] ?? null,
        map_lon: mapCoords?.[1] ?? null,
      },
      includeRestrictedParking: parkingVisibility.showRestrictedCustomer,
      includeUnverifiedParking: parkingVisibility.showUnverified,
    });
    if (
      response &&
      (response.status === "ok" || response.status === "empty") &&
      response.search_result
    ) {
      const { nextParams, nextOriginSource, nextAccessibility } =
        mapAiFiltersToSearchState(response.parsed_filters);
      setOriginSource(nextOriginSource);
      setAccessibilityParams(nextAccessibility);
      applyExternalResult(nextParams, response.search_result);
    }
  };

  const handleApplyAiDraft = (draft: AiParsedFilters) => {
    const { nextParams, nextOriginSource, nextAccessibility } =
      mapAiFiltersToSearchState(draft);
    setOriginSource(nextOriginSource);
    setAccessibilityParams(nextAccessibility);
    void runSearch(nextParams);
  };

  const handleApplyAiRelaxation = (option: AiRelaxationOption) => {
    markRelaxationApplied(option);
    const { nextParams, nextOriginSource, nextAccessibility } =
      mapAiFiltersToSearchState(option.filters);
    setOriginSource(nextOriginSource);
    setAccessibilityParams(nextAccessibility);
    void runSearch(nextParams);
  };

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
        originSource={originSource}
        geolocationState={geolocationState}
        onParamsChange={setParams}
        onAccessibilityParamsChange={setAccessibilityParams}
        onParkingVisibilityChange={setParkingVisibility}
        onOriginChange={handleOriginChange}
        onLocateMe={handleLocateMe}
        onUseUwCampus={handleUseUwCampus}
        onSubmit={() => void runSearch()}
        onReset={handleReset}
      />

      <AiSearchPanel
        aiState={aiState}
        hasDeviceLocation={deviceCoords !== null}
        hasMapOrigin={mapCoords !== null}
        isLocating={geolocationState.status === "locating"}
        onSubmitQuery={(query) => void handleAiSubmit(query)}
        onUpdateDraft={updateDraftFilters}
        onApplyDraft={handleApplyAiDraft}
        onApplyRelaxation={handleApplyAiRelaxation}
        onSelectPlace={handleSelectPlace}
        onLocateMe={handleLocateMe}
        onClear={clearAiSearch}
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
            originCoords={originCoords}
            originSource={originSource}
            originLabel={originLabel}
            onSelectPlace={handleSelectPlace}
            onSelectFacility={handleSelectFacility}
            onSelectOrigin={handleSelectOrigin}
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
