import L from "leaflet";
import { useEffect, useMemo, useRef, useState } from "react";
import { parkingGroup, type MapViewPlaceholderProps } from "../../types";

const CATEGORY_COLORS: Record<string, string> = {
  restaurant: "#68358c", cafe: "#b36128", grocery: "#126e64", cultural: "#414eaa", other: "#64748b",
};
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
  originCoords,
  onSelectPlace,
  onSelectFacility,
  onSelectOrigin,
}: MapViewPlaceholderProps) {
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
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
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      maxZoom: 19,
    }).addTo(map);

    map.on("click", (event: L.LeafletMouseEvent) => {
      if (pickingRef.current && onSelectOriginRef.current) {
        const wrapped = event.latlng.wrap();
        setPickingOrigin(false);
        onSelectOriginRef.current(wrapped.lat, wrapped.lng);
      }
    });

    const observer = new ResizeObserver(() => map.invalidateSize({ pan: false }));
    observer.observe(container);

    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = group;

    return () => {
      observer.disconnect();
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
        bubblingMouseEvents: false,
        radius: isSelected ? 10 : 6,
        color: isSelected ? "#991b1b" : "#553377",
        fillColor: isSelected ? "#ef4444" : (CATEGORY_COLORS[place.category] ?? CATEGORY_COLORS.other),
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
      marker.on("add", () => marker.getElement()?.setAttribute("aria-label", place.name));
      marker.on("click", () => {
        if (pickingRef.current && onSelectOriginRef.current) {
          setPickingOrigin(false);
          onSelectOriginRef.current(lat, lon);
          return;
        }
        onSelectPlaceRef.current(place.place_id);
      });
      marker.addTo(group);
      if (isSelected && !selectedFacilityId) marker.openPopup();
    }

    const addFacilityMarkers = (
      facilities: typeof visibleFacilities.transit,
      colorFor: (facility: (typeof visibleFacilities.transit)[number]) => string,
    ) => {
      for (const facility of facilities) {
        const isSelected = facility.facility_id === selectedFacilityId;
        const fillColor = colorFor(facility);
        const marker = L.circleMarker([facility.latitude, facility.longitude], {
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
        if (isSelected) marker.openPopup();
      }
    };

    addFacilityMarkers(visibleFacilities.transit, (facility) => facility.facility_type === "light_rail_station" ? "#4338ca" : "#2563eb");
    addFacilityMarkers(visibleFacilities.bicycleParking, () => "#16a34a");
    addFacilityMarkers(visibleFacilities.carParking, (facility) => {
      const groupKind = parkingGroup(facility);
      if (groupKind === "public") return "#0d9488";
      if (groupKind === "restricted") return "#d97706";
      return "#64748b";
    });

    if (selectedCoords) {
      map.setView(selectedCoords, Math.max(map.getZoom(), 15));
    } else if (bounds.isValid()) {
      map.fitBounds(bounds, { padding: [24, 24], maxZoom: 14 });
    }
  }, [
    mappablePlaces,
    selectedPlaceId,
    selectedFacilityId,
    originCoords,
    accessibilityState.data?.radius_m,
    visibleFacilities,
  ]);

  return (
    <section
      data-selected-place={selectedPlaceId ?? ""}
      className="sal-panel sal-panel--placeholder"
      aria-label="Interactive map"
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
            Origin ({originCoords[0].toFixed(4)}, {originCoords[1].toFixed(4)})
          </span>
        ) : null}
        <span className="sal-legend-item">
          <span className="sal-legend-dot" style={{ background: "#ef4444" }} />
          Selected place
        </span>
        {Object.entries(CATEGORY_COLORS).map(([category, color]) => (
          <span className="sal-legend-item" key={category}>
            <span className="sal-legend-dot" style={{ background: color }} />
            {category}
          </span>
        ))}
        <span className="sal-legend-item"><span className="sal-legend-dot" style={{ background: "#2563eb" }} />Bus</span>
        <span className="sal-legend-item"><span className="sal-legend-dot" style={{ background: "#4338ca" }} />Light rail</span>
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
      <p className="sal-muted">{mappablePlaces.length} places on this map page</p>
    </section>
  );
}
