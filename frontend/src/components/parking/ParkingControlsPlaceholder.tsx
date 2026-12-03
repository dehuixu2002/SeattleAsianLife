import type { ParkingControlsPlaceholderProps } from "../../types";

/**
 * Typed placeholder owned by Johnson Zhang (`xinyz62`) for `feature/ui`.
 */
export function ParkingControlsPlaceholder({
  accessibility,
  selectedFacilityId,
  parkingVisibility,
  onParkingVisibilityChange,
  onSelectFacility,
}: ParkingControlsPlaceholderProps) {
  const carParking = accessibility?.car_parking ?? [];
  const verifiedCount = carParking.filter(
    (item) => item.verification_status !== "unverified",
  ).length;
  const unverifiedCount = carParking.filter(
    (item) => item.verification_status === "unverified",
  ).length;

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
