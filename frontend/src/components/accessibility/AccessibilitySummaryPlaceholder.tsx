import {
  DISTANCE_CAVEAT,
  type AccessibilitySummaryPlaceholderProps,
} from "../../types";

/**
 * Typed placeholder owned by Johnson Zhang (`xinyz62`) for `feature/ui`.
 */
export function AccessibilitySummaryPlaceholder({
  selectedPlaceId,
  accessibility,
  selectedFacilityId,
  onSelectFacility,
}: AccessibilitySummaryPlaceholderProps) {
  const allNearby = accessibility
    ? [
        ...accessibility.transit_stops,
        ...accessibility.bicycle_parking,
        ...accessibility.car_parking,
      ]
    : [];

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
      {!selectedPlaceId || !accessibility ? (
        <p className="sal-muted">
          Select a place to inspect transit, bike, and parking accessibility.
        </p>
      ) : (
        <div>
          <p className="sal-muted">
            Status: <strong>{accessibility.status}</strong> · Radius:{" "}
            {accessibility.radius_m ?? "none"} {accessibility.distance_unit} ·
            Transit: {accessibility.transit_stops.length} · Bike:{" "}
            {accessibility.bicycle_parking.length} · Parking:{" "}
            {accessibility.car_parking.length}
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
              {allNearby.slice(0, 3).map((facility) => (
                <button
                  key={facility.facility_id}
                  type="button"
                  className="sal-btn"
                  aria-pressed={selectedFacilityId === facility.facility_id}
                  onClick={() => onSelectFacility(facility.facility_id)}
                >
                  {facility.name} ({facility.distance_m}m)
                </button>
              ))}
            </div>
          ) : null}
        </div>
      )}
    </section>
  );
}
