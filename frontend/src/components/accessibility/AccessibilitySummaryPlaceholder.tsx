import {
  DISTANCE_CAVEAT,
  parkingGroup,
  type AccessibilitySummaryPlaceholderProps,
} from "../../types";

/**
 * Typed placeholder owned by Johnson Zhang (`xinyz62`) for `feature/ui`.
 */
export function AccessibilitySummaryPlaceholder({
  selectedPlaceId,
  accessibilityState,
  visibleFacilities,
  selectedFacilityId,
  onSelectFacility,
  onReload,
}: AccessibilitySummaryPlaceholderProps) {
  const accessibility = accessibilityState.data;
  const allNearby = [
    ...visibleFacilities.transit, ...visibleFacilities.bicycleParking, ...visibleFacilities.carParking,
  ];

  const nonAvailableCategories = accessibility?.source_availability
    ? Object.entries(accessibility.source_availability)
        .filter(([, meta]) => meta.status === "not_loaded" || meta.status === "error")
        .map(([category, meta]) => `${category} (${meta.status})`)
    : [];

  return (
    <section
      className="sal-panel sal-panel--placeholder"
      aria-label="Accessibility summary placeholder"
    >
      <h2>Accessibility Placeholder (Johnson&apos;s `feature/ui` Scope)</h2>
      {!selectedPlaceId ? (
        <p className="sal-muted">
          Select a place to inspect transit, bike, and parking accessibility.
        </p>
      ) : accessibilityState.status === "loading" ? (
        <p role="status">Loading accessibility...</p>
      ) : accessibilityState.error ? (
        <div role="alert" className="sal-alert">
          Accessibility failed ({accessibilityState.error.code}): {accessibilityState.error.message}
          <button type="button" className="sal-btn" onClick={onReload}>Retry accessibility</button>
        </div>
      ) : accessibility ? (
        <div>
          <p className="sal-muted">
            Status: <strong>{accessibility.status}</strong> · Radius:{" "}
            {accessibility.radius_m ?? "none"} {accessibility.distance_unit} ·
            Transit: {visibleFacilities.transit.length} · Bike:{" "}
            {visibleFacilities.bicycleParking.length} · Parking:{" "}
            {visibleFacilities.carParking.length}
          </p>
          {nonAvailableCategories.length > 0 ? (
            <p className="sal-muted">
              Unavailable categories: {nonAvailableCategories.join(", ")}
            </p>
          ) : null}
          {accessibility.message ? (
            <p className="sal-muted">{accessibility.message}</p>
          ) : null}
          <p className="sal-muted">
            {accessibility.distance_caveat || DISTANCE_CAVEAT}
          </p>
          {allNearby.length > 0 ? (
            <div className="sal-actions">
              {allNearby.slice(0, 3).map((facility) => {
                const isParking = visibleFacilities.carParking.includes(facility);
                const accessNotice = facility.access_status === "customers" ? " · Customer parking"
                  : facility.access_status === "permit" ? " · Permit required" : "";
                return (
                  <button
                    key={facility.facility_id}
                    type="button"
                    className="sal-btn"
                    aria-pressed={selectedFacilityId === facility.facility_id}
                    onClick={() => onSelectFacility(facility.facility_id)}
                  >
                    {facility.name} ({Number(facility.distance_m.toFixed(2))}m)
                    {isParking && accessNotice}
                    {isParking && parkingGroup(facility) === "unverified" ? " · Unverified, check signage" : ""}
                  </button>
                );
              })}
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
