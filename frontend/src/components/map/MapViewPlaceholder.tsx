import L from "leaflet";
import { useEffect, useMemo, useRef, useState } from "react";
import { parkingGroup, type MapViewPlaceholderProps } from "../../types";

const SEATTLE_CENTER: [number, number] = [47.6559, -122.3095];

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/**
 * Interactive Leaflet map panel styled after Johnson's UW Discovery explorer,
 * supporting click-on-map origin picking, fit-to-results, and synchronized popups.
 */
export function MapViewPlaceholder({
  searchResult,
  selectedPlaceId,
  selectedFacilityId,
  accessibilityState,
  visibleFacilities,
  parkingVisibility,
  activeMode,
  originCoords,
  originSource,
  originLabel,
  onSelectPlace,
  onSelectFacility,
  onSelectOrigin,
}: MapViewPlaceholderProps) {
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
  const prevOriginKeyRef = useRef<string | null>(null);
  const [pickingOrigin, setPickingOrigin] = useState(false);

  const pickingRef = useRef(pickingOrigin);
  pickingRef.current = pickingOrigin;
  const onSelectPlaceRef = useRef(onSelectPlace);
  onSelectPlaceRef.current = onSelectPlace;
  const onSelectFacilityRef = useRef(onSelectFacility);
  onSelectFacilityRef.current = onSelectFacility;
  const onSelectOriginRef = useRef(onSelectOrigin);
  onSelectOriginRef.current = onSelectOrigin;

  const mappablePlaces = useMemo(
    () =>
      searchResult?.places.filter(
        (place) =>
          place.latitude !== null &&
          place.latitude !== undefined &&
          place.longitude !== null &&
          place.longitude !== undefined,
      ) ?? [],
    [searchResult],
  );

  const firstNearby =
    visibleFacilities.carParking[0] ??
    visibleFacilities.transit[0] ??
    visibleFacilities.bicycleParking[0] ??
    null;

  const fitResultsOnMap = () => {
    const map = mapRef.current;
    if (!map || mappablePlaces.length === 0) {
      return;
    }
    const bounds = L.latLngBounds(
      mappablePlaces.map((p) => [p.latitude as number, p.longitude as number]),
    );
    if (originCoords) {
      bounds.extend(originCoords);
    }
    if (bounds.isValid()) {
      map.fitBounds(bounds, { padding: [28, 28], maxZoom: 15 });
    }
  };

  useEffect(() => {
    const container = mapContainerRef.current;
    if (
      !container ||
      typeof window === "undefined" ||
      navigator.userAgent.toLowerCase().includes("jsdom")
    ) {
      return;
    }

    const map = L.map(container, {
      center: SEATTLE_CENTER,
      zoom: 12,
      scrollWheelZoom: true,
    });
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    map.on("click", (event: L.LeafletMouseEvent) => {
      if (pickingRef.current && onSelectOriginRef.current) {
        const wrapped = event.latlng.wrap();
        setPickingOrigin(false);
        onSelectOriginRef.current(wrapped.lat, wrapped.lng);
      }
    });

    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = group;

    return () => {
      group.clearLayers();
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) {
      return;
    }
    group.clearLayers();

    if (originCoords) {
      const popupTitle =
        originSource === "device"
          ? "My location"
          : originLabel ?? "Starting origin";
      L.circleMarker(originCoords, {
        radius: 8,
        color: "#ffffff",
        weight: 3,
        fillColor: "#723694",
        fillOpacity: 1,
      })
        .bindPopup(
          `<strong>${escapeHtml(popupTitle)}</strong><div>${originCoords[0].toFixed(4)}, ${originCoords[1].toFixed(4)}</div>`,
        )
        .addTo(group);
    }

    const bounds = L.latLngBounds([]);
    let selectedCoords: [number, number] | null = null;

    for (const place of mappablePlaces) {
      const lat = place.latitude as number;
      const lon = place.longitude as number;
      const isSelected = place.place_id === selectedPlaceId;
      bounds.extend([lat, lon]);
      if (isSelected) {
        selectedCoords = [lat, lon];
        const radius = accessibilityState.data?.radius_m ?? 500;
        L.circle([lat, lon], {
          radius,
          color: "#553377",
          weight: 1.5,
          fillColor: "#865fa1",
          fillOpacity: 0.09,
        }).addTo(group);
      }

      const marker = L.circleMarker([lat, lon], {
        radius: isSelected ? 10 : 6,
        color: isSelected ? "#991b1b" : "#553377",
        fillColor: isSelected ? "#ef4444" : "#865fa1",
        fillOpacity: 0.9,
        weight: isSelected ? 3 : 1.5,
      });

      const details = [
        `<strong>${escapeHtml(place.name)}</strong>`,
        `<div>${escapeHtml(place.category)}${place.cuisine ? ` · ${escapeHtml(place.cuisine)}` : ""}</div>`,
        place.address ? `<div>${escapeHtml(place.address)}</div>` : "",
        place.price != null ? `<div>~$${place.price.toFixed(0)}</div>` : "",
      ]
        .filter(Boolean)
        .join("");
      marker.bindPopup(details);
      marker.on("click", () => {
        if (pickingRef.current && onSelectOriginRef.current) {
          setPickingOrigin(false);
          onSelectOriginRef.current(lat, lon);
          return;
        }
        onSelectPlaceRef.current(place.place_id);
      });
      marker.addTo(group);
    }

    const addFacilityMarkers = (
      facilities: typeof visibleFacilities.transit,
      colorFor: (facility: (typeof visibleFacilities.transit)[number]) => string,
    ) => {
      for (const facility of facilities) {
        const isSelected = facility.facility_id === selectedFacilityId;
        const fillColor = colorFor(facility);
        const marker = L.circleMarker([facility.latitude, facility.longitude], {
          radius: isSelected ? 8 : 5,
          color: isSelected ? "#0f172a" : "#ffffff",
          fillColor,
          fillOpacity: 0.95,
          weight: isSelected ? 3 : 1.5,
        });
        const popup = [
          `<strong>${escapeHtml(facility.name)}</strong>`,
          `<div>${escapeHtml(facility.facility_type)} · ${Math.round(facility.distance_m)} m</div>`,
          facility.access_status ? `<div>Access: ${escapeHtml(facility.access_status)}</div>` : "",
          facility.verification_status
            ? `<div>Verification: ${escapeHtml(facility.verification_status)}</div>`
            : "",
          facility.capacity != null ? `<div>Capacity: ${facility.capacity}</div>` : "",
          facility.parking_rate ? `<div>Rate: ${escapeHtml(facility.parking_rate)}</div>` : "",
        ]
          .filter(Boolean)
          .join("");
        marker.bindPopup(popup);
        marker.on("click", () => onSelectFacilityRef.current(facility.facility_id));
        marker.addTo(group);
      }
    };

    addFacilityMarkers(visibleFacilities.transit, () => "#2563eb");
    addFacilityMarkers(visibleFacilities.bicycleParking, () => "#16a34a");
    addFacilityMarkers(visibleFacilities.carParking, (facility) => {
      const groupKind = parkingGroup(facility);
      if (groupKind === "public") return "#0d9488";
      if (groupKind === "restricted") return "#d97706";
      return "#64748b";
    });

    const originKey = originCoords
      ? `${originSource ?? "custom"}:${originCoords[0].toFixed(6)},${originCoords[1].toFixed(6)}`
      : null;
    const originChanged = originKey !== prevOriginKeyRef.current;
    prevOriginKeyRef.current = originKey;

    if (selectedCoords) {
      map.setView(selectedCoords, Math.max(map.getZoom(), 15));
    } else if (originCoords && originChanged) {
      map.setView(originCoords, Math.max(map.getZoom(), 14));
    } else if (bounds.isValid()) {
      map.fitBounds(bounds, { padding: [24, 24], maxZoom: 14 });
    }
  }, [
    mappablePlaces,
    selectedPlaceId,
    selectedFacilityId,
    originCoords,
    originSource,
    originLabel,
    accessibilityState.data?.radius_m,
    visibleFacilities,
  ]);

  return (
    <section
      className="sal-panel sal-panel--placeholder"
      aria-label="Map panel placeholder"
    >
      <div className="sal-map-toolbar">
        <h2>Interactive Seattle Map</h2>
        <div className="sal-actions">
          {onSelectOrigin ? (
            <button
              type="button"
              className={pickingOrigin ? "sal-btn sal-btn--primary" : "sal-btn"}
              onClick={() => setPickingOrigin((prev) => !prev)}
            >
              {pickingOrigin ? "Cancel picking (click map)" : "Choose starting point on map"}
            </button>
          ) : null}
          {mappablePlaces.length > 0 ? (
            <button type="button" className="sal-btn" onClick={fitResultsOnMap}>
              Show results on map
            </button>
          ) : null}
        </div>
      </div>
      {pickingOrigin ? (
        <p className="sal-muted" role="status">
          Click anywhere on the map to set your custom starting point.
        </p>
      ) : null}
      <div
        ref={mapContainerRef}
        className={pickingOrigin ? "sal-map-canvas sal-map-canvas--picking" : "sal-map-canvas"}
      />
      <div className="sal-map-legend" aria-label="Map marker legend">
        {originCoords ? (
          <span className="sal-legend-item">
            <span className="sal-legend-dot" style={{ background: "#723694" }} />
            {originLabel ??
              `${originSource === "device" ? "My location" : "Origin"} (${originCoords[0].toFixed(4)}, ${originCoords[1].toFixed(4)})`}
          </span>
        ) : null}
        <span className="sal-legend-item">
          <span className="sal-legend-dot" style={{ background: "#ef4444" }} />
          Selected place
        </span>
        <span className="sal-legend-item">
          <span className="sal-legend-dot" style={{ background: "#865fa1" }} />
          Places
        </span>
        <span className="sal-legend-item">
          <span className="sal-legend-dot" style={{ background: "#2563eb" }} />
          Transit
        </span>
        <span className="sal-legend-item">
          <span className="sal-legend-dot" style={{ background: "#16a34a" }} />
          Bike
        </span>
        <span className="sal-legend-item">
          <span className="sal-legend-dot" style={{ background: "#0d9488" }} />
          Public parking
        </span>
        <span className="sal-legend-item">
          <span className="sal-legend-dot" style={{ background: "#d97706" }} />
          Restricted parking
        </span>
        <span className="sal-legend-item">
          <span className="sal-legend-dot" style={{ background: "#64748b" }} />
          Unverified parking
        </span>
      </div>
      <p className="sal-muted">
        Mappable places: {mappablePlaces.length} · Selected place:{" "}
        <code>{selectedPlaceId ?? "none"}</code> · Selected facility:{" "}
        <code>{selectedFacilityId ?? "none"}</code> · Mode:{" "}
        <code>{activeMode || "all"}</code>
      </p>
      <p className="sal-muted">
        Active layers: Transit/Bike=
        {String(parkingVisibility.showTransitAndBike)}, PublicParking=
        {String(parkingVisibility.showPublicPermissive)}, RestrictedParking=
        {String(parkingVisibility.showRestrictedCustomer)}, UnverifiedParking=
        {String(parkingVisibility.showUnverified)}
      </p>
      <div className="sal-actions">
        {mappablePlaces[0] ? (
          <button
            type="button"
            className="sal-btn"
            onClick={() => onSelectPlace(mappablePlaces[0]!.place_id)}
          >
            Select First Mappable Place
          </button>
        ) : null}
        {firstNearby ? (
          <button
            type="button"
            className="sal-btn"
            onClick={() => onSelectFacility(firstNearby.facility_id)}
          >
            Select First Facility ({firstNearby.facility_type})
          </button>
        ) : null}
      </div>
    </section>
  );
}
