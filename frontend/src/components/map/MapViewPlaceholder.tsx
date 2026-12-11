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

function enableKeyboardMarker(marker: L.CircleMarker, label: string) {
  const element = marker.getElement();
  if (!(element instanceof SVGElement)) return;
  element.setAttribute("tabindex", "0");
  element.setAttribute("role", "button");
  element.setAttribute("aria-label", label);
  element.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      event.stopPropagation();
      marker.fire("click");
    }
  });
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
  originCoords,
  onSelectPlace,
  onSelectFacility,
  onSelectOrigin,
}: MapViewPlaceholderProps) {
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
  const [pickingOrigin, setPickingOrigin] = useState(false);
  const [basemapUnavailable, setBasemapUnavailable] = useState(false);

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
    let loadedTile = false;
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19,
    })
      .on("loading", () => { loadedTile = false; })
      .on("tileload", () => { loadedTile = true; })
      .on("load", () => setBasemapUnavailable(!loadedTile))
      .addTo(map);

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
    if (!pickingOrigin) return;
    const cancel = (event: KeyboardEvent) => {
      if (event.key === "Escape") setPickingOrigin(false);
    };
    window.addEventListener("keydown", cancel);
    return () => window.removeEventListener("keydown", cancel);
  }, [pickingOrigin]);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) {
      return;
    }
    const openPopup = group.getLayers().find(
      (layer): layer is L.CircleMarker => layer instanceof L.CircleMarker && layer.isPopupOpen(),
    )?.options.className;
    group.clearLayers();

    if (originCoords) {
      L.circleMarker(originCoords, {
        radius: 8,
        color: "#ffffff",
        weight: 3,
        fillColor: "#723694",
        fillOpacity: 1,
      })
        .bindPopup(
          `<strong>Starting origin</strong><div>${originCoords[0].toFixed(4)}, ${originCoords[1].toFixed(4)}</div>`,
        )
        .addTo(group);
    }

    for (const place of mappablePlaces) {
      const lat = place.latitude as number;
      const lon = place.longitude as number;
      const isSelected = place.place_id === selectedPlaceId;
      if (isSelected) {
        const radius = accessibilityState.data?.radius_m ?? 500;
        L.circle([lat, lon], {
          radius,
          color: "#553377",
          weight: 1.5,
          fillColor: "#865fa1",
          fillOpacity: 0.09,
          interactive: false,
        }).addTo(group);
      }

      const marker = L.circleMarker([lat, lon], {
        className: `sal-place-pin-${place.place_id}`,
        bubblingMouseEvents: false,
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
      enableKeyboardMarker(marker, `Place on map: ${place.name}`);
      if (marker.options.className === openPopup && isSelected) marker.openPopup();
    }

    const addFacilityMarkers = (
      facilities: typeof visibleFacilities.transit,
      colorFor: (facility: (typeof visibleFacilities.transit)[number]) => string,
    ) => {
      for (const facility of facilities) {
        const isSelected = facility.facility_id === selectedFacilityId;
        const fillColor = colorFor(facility);
        const marker = L.circleMarker([facility.latitude, facility.longitude], {
          className: `sal-facility-pin-${facility.facility_id}`,
          bubblingMouseEvents: false,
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
        marker.on("click", () => {
          if (pickingRef.current && onSelectOriginRef.current) {
            setPickingOrigin(false);
            onSelectOriginRef.current(facility.latitude, facility.longitude);
            return;
          }
          onSelectFacilityRef.current(facility.facility_id);
        });
        marker.addTo(group);
        enableKeyboardMarker(marker, `Facility on map: ${facility.name}`);
        if (marker.options.className === openPopup && isSelected) marker.openPopup();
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

  }, [
    mappablePlaces,
    selectedPlaceId,
    selectedFacilityId,
    originCoords,
    accessibilityState.data?.radius_m,
    visibleFacilities,
  ]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const selected = mappablePlaces.find((place) => place.place_id === selectedPlaceId);
    if (selected && selected.latitude != null && selected.longitude != null) {
      map.setView([selected.latitude, selected.longitude], Math.max(map.getZoom(), 15), {
        animate: false,
      });
      return;
    }
    const bounds = L.latLngBounds(
      mappablePlaces.map((place) => [place.latitude as number, place.longitude as number]),
    );
    if (bounds.isValid()) {
      map.fitBounds(bounds, { padding: [24, 24], maxZoom: 14, animate: false });
    }
  }, [mappablePlaces, selectedPlaceId]);

  return (
    <section
      className="sal-panel sal-map-panel"
      aria-label="Seattle discovery map"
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
              {pickingOrigin ? "Cancel picking" : "Choose starting point on map"}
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
          Click the map to set your starting point. Press Escape to cancel.
        </p>
      ) : null}
      <div
        ref={mapContainerRef}
        className={pickingOrigin ? "sal-map-canvas sal-map-canvas--picking" : "sal-map-canvas"}
      />
      {basemapUnavailable ? (
        <p className="sal-map-warning" role="status">Map tiles unavailable. Pins and results are still available.</p>
      ) : null}
      <div className="sal-map-legend" aria-label="Map marker legend">
        {originCoords ? (
          <span className="sal-legend-item">
            <span className="sal-legend-dot" style={{ background: "#723694" }} />
            Origin ({originCoords[0].toFixed(4)}, {originCoords[1].toFixed(4)})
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
      <p className="sal-visually-hidden">
        Mappable places: {mappablePlaces.length} · Selected place:{" "}
        <code>{selectedPlaceId ?? "none"}</code> · Selected facility:{" "}
        <code>{selectedFacilityId ?? "none"}</code>
      </p>
    </section>
  );
}
