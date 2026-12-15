import { FacilityDirections } from "../common/FacilityDirections";
import { displayAddress } from "../common/displayAddress";
import { divIcon, latLngBounds, type LatLngTuple, type LeafletEventHandlerFnMap, type Map, type Marker as LeafletMarker } from "leaflet";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Circle, MapContainer, Marker, Popup, TileLayer, useMap, useMapEvents } from "react-leaflet";
import { parkingGroup, parkingPrice, type MapViewProps, type NearbyFacilityRecord } from "../../types";
import { TransitCredit } from "../common/DataSources";

const TILE_PREFERENCE = "sal_map_tiles";

function initialTiles() {
  try {
    return localStorage.getItem(TILE_PREFERENCE) !== "off";
  } catch {
    return false;
  }
}

const SEATTLE_CENTER: LatLngTuple = [47.6559, -122.3095];
const PIN_TYPES = {
  place: ["●", "Place"],
  selected: ["●", "Selected place"],
  origin: ["⊙", "Starting point"],
  transit: ["T", "Transit"],
  bike: ["B", "Bicycle parking"],
  public: ["P", "Public parking"],
  restricted: ["R", "Restricted parking"],
  curb: ["S", "Street restrictions"],
  unverified: ["?", "Unverified parking"],
} as const;

type Pin = keyof typeof PIN_TYPES;
const pins = Object.fromEntries(Object.entries(PIN_TYPES).map(([kind, [symbol]]) => [
  kind,
  divIcon({
    className: "sal-map-marker",
    html: `<span aria-hidden="true" class="sal-map-pin sal-map-pin--${kind}">${symbol}</span>`,
    iconSize: [22, 22],
    iconAnchor: [11, 11],
    popupAnchor: [0, -10],
  }),
]));

function coordinates(record: { latitude?: number | null; longitude?: number | null }): LatLngTuple | null {
  const { latitude, longitude } = record;
  if (latitude == null || longitude == null || !Number.isFinite(latitude) ||
    !Number.isFinite(longitude) || Math.abs(latitude) > 90 || Math.abs(longitude) > 180) {
    return null;
  }
  return [latitude, longitude];
}

function fitResults(map: Map, points: LatLngTuple[], origin?: LatLngTuple | null) {
  const bounds = latLngBounds(points);
  if (origin) bounds.extend(origin);
  if (bounds.isValid()) map.fitBounds(bounds, { padding: [28, 28], maxZoom: 14, animate: false });
}

function MapViewport({ points, origin, selected, onPick }: {
  points: LatLngTuple[];
  origin?: LatLngTuple | null;
  selected: LatLngTuple | null;
  onPick?: (lat: number, lon: number) => void;
}) {
  const map = useMap();
  const [latitude, longitude] = selected ?? [];
  useMapEvents({
    click: ({ latlng }) => {
      const wrapped = latlng.wrap();
      onPick?.(wrapped.lat, wrapped.lng);
    },
  });

  useEffect(() => {
    if (latitude != null && longitude != null) {
      map.setView([latitude, longitude], Math.max(map.getZoom(), 15), { animate: false });
    } else {
      fitResults(map, points, origin);
    }
  }, [map, points, origin, latitude, longitude]);

  return null;
}

function MapPin({ position, kind, label, active, onSelect, picking, children }: {
  position: LatLngTuple;
  kind: Pin;
  label: string;
  active?: boolean;
  onSelect?: () => void;
  picking?: boolean;
  children: ReactNode;
}) {
  const marker = useRef<LeafletMarker>(null);

  useEffect(() => {
    const element = marker.current?.getElement();
    if (!element) return;
    element.setAttribute("aria-label", label);
    if (active != null) element.setAttribute("aria-pressed", String(active));
    const activate = (event: KeyboardEvent) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        event.stopPropagation();
        marker.current?.fire("click");
      }
    };
    element.addEventListener("keydown", activate);
    return () => element.removeEventListener("keydown", activate);
  }, [label, active, kind]);

  return (
    <Marker
      ref={marker}
      position={position}
      icon={pins[kind]}
      title={label}
      zIndexOffset={active ? 1000 : kind === "place" || kind === "origin" ? 500 : 0}
      bubblingMouseEvents={false}
      eventHandlers={onSelect ? { click: onSelect } : undefined}
    >
      {picking ? null : <Popup autoPan={false}>{children}</Popup>}
    </Marker>
  );
}

export function MapView({
  searchResult,
  selectedPlace,
  selectedPlaceId,
  selectedFacilityId,
  radiusM,
  visibleFacilities,
  showNearby,
  showProviderCredits,
  onToggleNearby,
  parkingVisibility,
  onParkingVisibilityChange,
  originCoords,
  onSelectPlace,
  onSelectFacility,
  onSelectOrigin,
}: MapViewProps) {
  const map = useRef<Map | null>(null);
  const pickButton = useRef<HTMLButtonElement>(null);
  const [tiles, setTiles] = useState(initialTiles);
  const [temporaryPreference, setTemporaryPreference] = useState(false);
  function changeTiles(enabled: boolean) {
    setTiles(enabled);
    try {
      if (enabled) localStorage.removeItem(TILE_PREFERENCE);
      else localStorage.setItem(TILE_PREFERENCE, "off");
      setTemporaryPreference(false);
    } catch {
      setTemporaryPreference(true);
    }
  }
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState(false);
  const originHandler = useRef(onSelectOrigin);
  useEffect(() => {
    if (originHandler.current !== onSelectOrigin) {
      originHandler.current = onSelectOrigin;
      setLocating(false);
    }
  }, [onSelectOrigin]);
  useEffect(() => {
    if (!locating) return;
    let active = true;
    const failed = () => {
      if (!active) return;
      setLocating(false);
      setLocationError(true);
    };
    if (!navigator.geolocation) failed();
    else navigator.geolocation.getCurrentPosition(({ coords }) => {
      if (!active) return;
      setLocating(false);
      originHandler.current?.(coords.latitude, coords.longitude);
    }, failed, { timeout: 10000 });
    return () => { active = false; };
  }, [locating]);
  const loadedTile = useRef(false);
  const [pickingOrigin, setPickingOrigin] = useState(false);
  const [basemapUnavailable, setBasemapUnavailable] = useState(false);
  const tileEvents = useMemo<LeafletEventHandlerFnMap>(() => ({
    loading: () => { loadedTile.current = false; },
    tileload: () => { loadedTile.current = true; },
    load: () => setBasemapUnavailable(!loadedTile.current),
  }), []);

  const mapPlaces = useMemo(() => (searchResult?.places ?? []).flatMap((place) => {
    const position = coordinates(place);
    return position ? [{ place, position }] : [];
  }), [searchResult]);
  const other = searchResult?.starts?.[1];
  const pagePoints = useMemo(() => {
    const points = mapPlaces.map(({ position }) => position);
    if (other) points.push([other.lat, other.lon]);
    return points;
  }, [mapPlaces, other]);
  const selectedOnPage = mapPlaces.find(({ place }) => place.place_id === selectedPlaceId);
  const selectedOffPage = selectedPlace?.place_id === selectedPlaceId && selectedPlace
    ? coordinates(selectedPlace)
    : null;
  const selectedPosition = selectedOnPage?.position ?? selectedOffPage;
  const mappedPlaces = !selectedOnPage && selectedOffPage && selectedPlace
    ? [...mapPlaces, { place: selectedPlace, position: selectedOffPage }]
    : mapPlaces;

  useEffect(() => {
    if (!pickingOrigin) return;
    const cancel = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setPickingOrigin(false);
        pickButton.current?.focus();
      }
    };
    window.addEventListener("keydown", cancel);
    return () => window.removeEventListener("keydown", cancel);
  }, [pickingOrigin]);

  function pickOrigin(lat: number, lon: number) {
    setPickingOrigin(false);
    onSelectOrigin?.(lat, lon);
    pickButton.current?.focus();
  }

  function drawFacilities(facilities: NearbyFacilityRecord[], layer: "transit" | "bike" | "parking") {
    return facilities.map((facility) => {
      const position = coordinates(facility);
      const kind = facility.facility_type === "street_parking"
        ? "curb" : layer === "parking" ? parkingGroup(facility) : layer;
      if (!position || !kind) return null;
      return (
        <MapPin
          key={facility.facility_id}
          position={position}
          kind={kind}
          active={facility.facility_id === selectedFacilityId}
          label={`Facility on map: ${facility.name} · ${PIN_TYPES[kind][1]}`}
          picking={pickingOrigin}
          onSelect={() => pickingOrigin
            ? pickOrigin(position[0], position[1]) : onSelectFacility(facility.facility_id)}
        >
          <strong>{facility.name}</strong>
          <div>{PIN_TYPES[kind][1]} · {Math.round(facility.distance_m)} m straight-line</div>
          {layer === "parking" ? <div>{parkingPrice(facility)}</div> : null}
          {layer === "parking" && facility.restrictions ? <div>{facility.restrictions}</div> : null}
          <FacilityDirections facility={facility} />
          {facility.capacity != null ? <div>Static capacity: {facility.capacity}</div> : null}
        </MapPin>
      );
    });
  }

  return (
    <section className="sal-panel sal-map-panel" aria-label="Seattle discovery map">
      <div className="sal-map-toolbar">
        <h2>Explore Seattle</h2>
        <div className="sal-actions">
          {onSelectOrigin && (
            <button type="button" className="sal-btn sal-locate" aria-label={locating ? "Cancel location" : "Use my location"} onClick={() => {
              setLocationError(false);
              setPickingOrigin(false);
              setLocating(!locating);
            }}>{locating ? "Cancel location" : "Use my location"}</button>
          )}
          {onSelectOrigin ? (
            <button
              ref={pickButton}
              type="button"
              className={pickingOrigin ? "sal-btn sal-btn--primary" : "sal-btn"}
              aria-pressed={pickingOrigin}
              onClick={() => {
                setLocating(false);
                setLocationError(false);
                map.current?.closePopup();
                setPickingOrigin((previous) => !previous);
              }}
            >
              {pickingOrigin ? "Cancel" : "Set starting point"}
            </button>
          ) : null}
          {pickingOrigin ? (
            <button type="button" className="sal-btn" onClick={() => {
              const center = map.current?.getCenter().wrap();
              if (center) pickOrigin(center.lat, center.lng);
            }}>
              Use map center
            </button>
          ) : null}
          {pagePoints.length > 0 || originCoords ? (
            <button type="button" className="sal-btn"
              onClick={() => { if (map.current) fitResults(map.current, pagePoints, originCoords); }}>
              Fit places
            </button>
          ) : null}
          {selectedPlaceId ? (
            <button type="button" className="sal-btn" aria-pressed={showNearby} onClick={onToggleNearby}>
              Getting there
            </button>
          ) : null}
        </div>
      </div>
      {locationError && <p role="status">Location unavailable. Set your starting point on the map.</p>}
      {pickingOrigin ? (
        <p className="sal-muted" role="status">Click the map to set your starting point. Press Escape to cancel.</p>
      ) : null}
      {showNearby && selectedPlaceId ? (
        <details className="sal-disclosure sal-map-options">
          <summary>Map options</summary>
          <div className="sal-toggles">
            {([
              ["showTransitAndBike", "Transit and bike racks"],
              ["showPublicPermissive", "Public parking"],
              ["showRestrictedCustomer", "Customer and permit parking"],
              ["showCurb", "Street rules · check signs"],
              ["showUnverified", "Parking that needs verification"],
            ] as const).map(([key, label]) => (
              <label key={key}>
                <input type="checkbox" checked={parkingVisibility[key]}
                  onChange={(event) => onParkingVisibilityChange({
                    ...parkingVisibility, [key]: event.target.checked,
                  })} />
                {label}
              </label>
            ))}
          </div>
        </details>
      ) : null}
      <details className="sal-disclosure">
        <summary>Location &amp; map privacy</summary>
        <p>Use my location asks once per click. This site's server uses the point to calculate
          distances without saving it. Clear filters removes your point and question.
          Directions open Google Maps or Apple Maps when you follow a link.</p>
        <label><input type="checkbox" checked={tiles} onChange={e => changeTiles(e.target.checked)} />
          Load OpenStreetMap tiles. Requests reveal your IP and the area on screen.</label>
        {temporaryPreference && <p role="status">This choice applies only to this page.</p>}
      </details>
      <div className={pickingOrigin ? "sal-map-frame sal-map-frame--picking" : "sal-map-frame"}>
        <MapContainer ref={map} center={SEATTLE_CENTER} zoom={12} className="sal-map-canvas">
          {tiles && <TileLayer
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
            maxZoom={19}
            eventHandlers={tileEvents}
          />}
          <MapViewport points={pagePoints} origin={originCoords} selected={selectedPosition}
            onPick={pickingOrigin ? pickOrigin : undefined} />
          {selectedPosition && showNearby ? (
            <Circle center={selectedPosition} radius={radiusM}
              pathOptions={{ color: "#553377", weight: 1.5, fillOpacity: 0.09, interactive: false }} />
          ) : null}
          {originCoords ? (
            <MapPin position={originCoords} kind="origin" label="Starting point" picking={pickingOrigin}
              onSelect={pickingOrigin ? () => pickOrigin(...originCoords) : undefined}>
              <strong>{searchResult?.starts?.[0]?.label ?? "Starting point"}</strong>
            </MapPin>
          ) : null}
          {other && <MapPin position={[other.lat, other.lon]} kind="origin" label={other.label}
            picking={pickingOrigin} onSelect={pickingOrigin ? () => pickOrigin(other.lat, other.lon) : undefined}>
            <strong>{other.label}</strong>
          </MapPin>}
          {showNearby ? drawFacilities(visibleFacilities.transit, "transit") : null}
          {showNearby ? drawFacilities(visibleFacilities.bicycleParking, "bike") : null}
          {showNearby ? drawFacilities(visibleFacilities.carParking, "parking") : null}
          {mappedPlaces.map(({ place, position }) => (
            <MapPin
              key={place.place_id}
              position={position}
              kind={place.place_id === selectedPlaceId ? "selected" : "place"}
              active={place.place_id === selectedPlaceId}
              label={`Place on map: ${place.name}`}
              picking={pickingOrigin}
              onSelect={() => pickingOrigin
                ? pickOrigin(position[0], position[1]) : onSelectPlace(place.place_id)}
            >
              <strong className="sal-place-name">{place.name}</strong>
              <div>{place.category}{place.cuisine ? ` · ${place.cuisine}` : ""}</div>
              {place.address ? <div className="sal-place-address">{displayAddress(place.address)}</div> : null}
            </MapPin>
          ))}
        </MapContainer>
      </div>
      {showNearby && (visibleFacilities.curbTotal ?? 0) > 100 && (
        <p role="status">Showing the nearest 100 of {visibleFacilities.curbTotal} street segments.</p>
      )}
      {tiles && basemapUnavailable ? (
        <p className="sal-map-warning" role="status">Map tiles unavailable. Pins and results are still available.</p>
      ) : null}
      {showNearby && showProviderCredits ? <TransitCredit stops={visibleFacilities.transit} /> : null}
      <details className="sal-disclosure sal-map-key">
        <summary>Map key</summary>
        <div className="sal-map-legend">
        {Object.entries(PIN_TYPES).filter(([kind]) => {
          if (kind === "origin") return Boolean(originCoords);
          if (kind === "selected") return Boolean(selectedPosition);
          return showNearby || kind === "place";
        })
          .map(([kind, [symbol, name]]) => (
            <span className="sal-legend-item" key={kind}>
              <span aria-hidden="true" className={`sal-map-pin sal-map-pin--${kind}`}>{symbol}</span>
              {kind === "origin" && originCoords
                ? "Chosen starting point" : name}
            </span>
          ))}
        </div>
      </details>
      <p className="sal-visually-hidden" role="status">
        {selectedOnPage ? `Selected ${selectedOnPage.place.name}`
          : selectedPlace?.place_id === selectedPlaceId && selectedPlace
            ? `Selected ${selectedPlace.name}` : "No place selected"}
      </p>
    </section>
  );
}
