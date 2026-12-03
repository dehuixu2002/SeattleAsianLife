import type { MapViewPlaceholderProps } from "../../types";

/**
 * Typed placeholder owned by Johnson Zhang (`xinyz62`) for `feature/ui`.
 * Full Leaflet map markers, popups, and clustering will replace this shell.
 */
export function MapViewPlaceholder({
  searchResult,
  selectedPlaceId,
  selectedFacilityId,
  visibleFacilities,
  parkingVisibility,
  activeMode,
  onSelectPlace,
  onSelectFacility,
}: MapViewPlaceholderProps) {
  const mappablePlaces =
    searchResult?.places.filter(
      (place) =>
        place.latitude !== null &&
        place.latitude !== undefined &&
        place.longitude !== null &&
        place.longitude !== undefined,
    ) ?? [];
  const firstNearby =
    visibleFacilities.carParking[0] ??
    visibleFacilities.transit[0] ??
    visibleFacilities.bicycleParking[0] ??
    null;

  return (
    <section
      className="sal-panel sal-panel--placeholder"
      aria-label="Map panel placeholder"
    >
      <h2>Map View Placeholder (Johnson&apos;s `feature/ui` Scope)</h2>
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
