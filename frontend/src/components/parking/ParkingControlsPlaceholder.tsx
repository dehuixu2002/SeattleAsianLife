import { parkingGroup, type ParkingControlsPlaceholderProps } from "../../types";

/** Parking overlay controls and selected facility provenance inspector. */
export function ParkingControlsPlaceholder({
  visibleFacilities,
  selectedFacilityId,
  parkingVisibility,
  onParkingVisibilityChange,
  onSelectFacility,
}: ParkingControlsPlaceholderProps) {
  const unverifiedCount = visibleFacilities.carParking.filter(
    (item) => parkingGroup(item) === "unverified",
  ).length;
  const verifiedCount = visibleFacilities.carParking.length - unverifiedCount;

  const selectedFacility = selectedFacilityId
    ? [
        ...visibleFacilities.carParking,
        ...visibleFacilities.transit,
        ...visibleFacilities.bicycleParking,
      ].find((item) => item.facility_id === selectedFacilityId) ?? null
    : null;

  return (
    <section
      className="sal-panel sal-panel--placeholder"
      aria-label="Parking controls placeholder"
    >
      <h2>Parking Overlay &amp; Provenance</h2>
      <p className="sal-muted">
        Verified/restricted parking: {verifiedCount} (public visible:{" "}
        {String(parkingVisibility.showPublicPermissive)}, restricted visible:{" "}
        {String(parkingVisibility.showRestrictedCustomer)}) · Unverified SDOT/OSM:{" "}
        {unverifiedCount} (visible: {String(parkingVisibility.showUnverified)},
        hidden by default)
      </p>
      <div className="sal-actions">
        <button
          type="button"
          className="sal-btn"
          onClick={() =>
            onParkingVisibilityChange({
              ...parkingVisibility,
              showUnverified: !parkingVisibility.showUnverified,
            })
          }
        >
          Toggle Unverified Parking
        </button>
        {selectedFacilityId ? (
          <button
            type="button"
            className="sal-btn"
            onClick={() => onSelectFacility(null)}
          >
            Clear Selected Facility ({selectedFacilityId})
          </button>
        ) : null}
      </div>
      {selectedFacility ? (
        <div className="sal-subcard" style={{ marginTop: "0.75rem" }}>
          <h3>Selected Facility Provenance</h3>
          <p className="sal-muted">
            <strong>{selectedFacility.name}</strong> ({selectedFacility.facility_type}) · Source:{" "}
            {selectedFacility.source} (<code>{selectedFacility.source_id}</code>)
          </p>
          {selectedFacility.address || selectedFacility.operating_hours ? (
            <p className="sal-muted">
              {selectedFacility.address ? `Address: ${selectedFacility.address}` : ""}
              {selectedFacility.address && selectedFacility.operating_hours ? " · " : ""}
              {selectedFacility.operating_hours ? `Hours: ${selectedFacility.operating_hours}` : ""}
            </p>
          ) : null}
          {parkingGroup(selectedFacility) !== null &&
          visibleFacilities.carParking.some((item) => item.facility_id === selectedFacility.facility_id) ? (
            <p className="sal-muted">
              Access: <strong>{selectedFacility.access_status ?? "unknown"}</strong> ·
              Verification: <strong>{selectedFacility.verification_status ?? "unverified"}</strong>{" "}
              · Pricing: <strong>{selectedFacility.pricing_status ?? "unknown"}</strong>
            </p>
          ) : null}
          {selectedFacility.restrictions ? (
            <p className="sal-muted">Restrictions: {selectedFacility.restrictions}</p>
          ) : null}
          {visibleFacilities.carParking.some((item) => item.facility_id === selectedFacility.facility_id) ? (
            <p className="sal-muted">
              Posted rate: {selectedFacility.parking_rate ?? "Unknown"} &middot; Check current signage.
            </p>
          ) : null}
          {selectedFacility.updated_at ? (
            <p className="sal-muted">Record updated: {selectedFacility.updated_at}</p>
          ) : null}
          {selectedFacility.source_provenance ? (
            <p className="sal-muted">
              Provenance:{" "}
              <code>{JSON.stringify(selectedFacility.source_provenance)}</code>
            </p>
          ) : null}
          {selectedFacility.conflict_details ? (
            <p className="sal-muted">
              Conflicts:{" "}
              <code>{JSON.stringify(selectedFacility.conflict_details)}</code>
            </p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
