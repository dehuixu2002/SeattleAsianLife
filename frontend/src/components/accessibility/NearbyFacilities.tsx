import {
  DISTANCE_CAVEAT,
  parkingGroup,
  type NearbyFacilitiesProps,
  type NearbyFacilityRecord,
} from "../../types";

/** Grouped transit, bike, and car parking accessibility panel with per-source status. */
export function NearbyFacilities({
  selectedPlaceId,
  accessibilityState,
  visibleFacilities,
  parkingVisibility,
  selectedFacilityId,
  onSelectFacility,
  onReload,
}: NearbyFacilitiesProps) {
  const accessibility = accessibilityState.data;
  const nonAvailableCategories = accessibility?.source_availability
    ? Object.entries(accessibility.source_availability)
        .filter(([, meta]) => meta.status === "not_loaded" || meta.status === "error")
        .map(([category, meta]) => `${category} (${meta.status})`)
    : [];

  const renderFacilityButton = (facility: NearbyFacilityRecord, isParking: boolean) => {
    const accessNotice =
      facility.access_status === "customers"
        ? " · Customer parking"
        : facility.access_status === "permit"
          ? " · Permit required"
          : "";
    return (
      <button
        key={facility.facility_id}
        type="button"
        className={
          selectedFacilityId === facility.facility_id
            ? "sal-result-item sal-result-item--selected"
            : "sal-result-item"
        }
        aria-pressed={selectedFacilityId === facility.facility_id}
        onClick={() => onSelectFacility(facility.facility_id)}
      >
        <div>
          <strong>
            {facility.name} ({Number(facility.distance_m.toFixed(2))}m)
            {isParking && accessNotice}
            {isParking && parkingGroup(facility) === "unverified"
              ? " · Unverified, check signage"
              : ""}
          </strong>
        </div>
        <div className="sal-muted">
          <span className="sal-badge">{facility.facility_type}</span>
          {facility.route_ids ? `Routes: ${facility.route_ids} · ` : ""}
          {facility.capacity != null ? `Static capacity: ${facility.capacity} · ` : ""}
          {isParking ? `Rate: ${facility.parking_rate ?? "Unknown"} · ` : ""}
          {isParking && facility.access_status ? `Access: ${facility.access_status}` : facility.source}
        </div>
      </button>
    );
  };

  return (
    <section
      className="sal-panel"
      aria-label="Nearby facilities"
    >
      <h2>Nearby Transit, Bike &amp; Car Parking</h2>
      {!selectedPlaceId ? (
        <p className="sal-muted">
          Select a place to inspect transit, bike, and parking accessibility.
        </p>
      ) : accessibilityState.status === "loading" ? (
        <p role="status">Loading accessibility...</p>
      ) : accessibilityState.error ? (
        <div role="alert" className="sal-alert">
          Accessibility failed ({accessibilityState.error.code}):{" "}
          {accessibilityState.error.message}
          <button type="button" className="sal-btn" onClick={onReload}>
            Retry accessibility
          </button>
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

          <div className="sal-group-grid">
            <div className="sal-subcard">
              <h3>Transit ({visibleFacilities.transit.length})</h3>
              {visibleFacilities.transit.length > 0 ? (
                <div className="sal-stack">
                  {visibleFacilities.transit.map((f) => renderFacilityButton(f, false))}
                </div>
              ) : (
                <p className="sal-muted">
                  {parkingVisibility.showTransitAndBike
                    ? accessibility.source_availability?.transit?.message ?? "No nearby transit."
                    : "Transit layer is hidden."}
                </p>
              )}
            </div>

            <div className="sal-subcard">
              <h3>Bicycle Parking ({visibleFacilities.bicycleParking.length})</h3>
              {visibleFacilities.bicycleParking.length > 0 ? (
                <div className="sal-stack">
                  {visibleFacilities.bicycleParking.map((f) => renderFacilityButton(f, false))}
                </div>
              ) : (
                <p className="sal-muted">
                  {parkingVisibility.showTransitAndBike
                    ? accessibility.source_availability?.bicycle_parking?.message ?? "No nearby bike racks."
                    : "Bicycle parking layer is hidden."}
                </p>
              )}
            </div>

            <div className="sal-subcard">
              <h3>Car Parking ({visibleFacilities.carParking.length})</h3>
              {visibleFacilities.carParking.length > 0 ? (
                <div className="sal-stack">
                  {visibleFacilities.carParking.map((f) => renderFacilityButton(f, true))}
                </div>
              ) : (
                <p className="sal-muted">
                  {!parkingVisibility.showPublicPermissive && !parkingVisibility.showRestrictedCustomer &&
                    !parkingVisibility.showUnverified
                    ? "All parking layers are hidden."
                    : accessibility.source_availability?.car_parking?.message ?? "No eligible nearby car parking."}
                </p>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
