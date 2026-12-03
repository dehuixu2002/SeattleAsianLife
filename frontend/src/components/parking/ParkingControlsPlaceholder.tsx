import { parkingGroup, type ParkingControlsPlaceholderProps } from "../../types";

/**
 * Typed placeholder owned by Johnson Zhang (`xinyz62`) for `feature/ui`.
 */
export function ParkingControlsPlaceholder({
  visibleFacilities,
  selectedFacilityId,
  parkingVisibility,
  onParkingVisibilityChange,
  onSelectFacility,
}: ParkingControlsPlaceholderProps) {
  const unverifiedCount = visibleFacilities.carParking.filter((item) => parkingGroup(item) === "unverified").length;
  const verifiedCount = visibleFacilities.carParking.length - unverifiedCount;

  return (
    <section
      className="sal-panel sal-panel--placeholder"
      aria-label="Parking controls placeholder"
    >
      <h2>Parking Overlay Placeholder (Johnson&apos;s `feature/ui` Scope)</h2>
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
    </section>
  );
}
