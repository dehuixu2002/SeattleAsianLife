import {
  parkingGroup,
  type NearbyFacilitiesProps,
  type NearbyFacilityRecord,
} from "../../types";
import { TransitCredit } from "../common/DataSources";

export function NearbyFacilities({
  selectedPlaceId,
  accessibilityState,
  visibleFacilities,
  parkingVisibility,
  selectedFacilityId,
  onSelectFacility,
  onReload,
  showProviderCredits,
}: NearbyFacilitiesProps) {
  const data = accessibilityState.data;
  const groups = [
    { key: "transit", title: "Transit stops", items: visibleFacilities.transit,
      enabled: parkingVisibility.showTransitAndBike },
    { key: "bicycle_parking", title: "Bike racks", items: visibleFacilities.bicycleParking,
      enabled: parkingVisibility.showTransitAndBike },
    { key: "car_parking", title: "Parking", items: visibleFacilities.carParking,
      enabled: parkingVisibility.showPublicPermissive || parkingVisibility.showRestrictedCustomer ||
        parkingVisibility.showUnverified },
  ] as const;

  function facilityRow(facility: NearbyFacilityRecord, parking: boolean) {
    const access = facility.access_status === "customers"
      ? "Customers only" : facility.access_status === "permit" ? "Permit required" : null;
    return (
      <button key={facility.facility_id} type="button"
        className="sal-result-item"
        aria-pressed={selectedFacilityId === facility.facility_id}
        onClick={() => onSelectFacility(facility.facility_id)}>
        <strong>{facility.name}</strong>
        <div className="sal-muted">
          {Math.round(facility.distance_m)} m
          {facility.route_ids ? ` · Routes ${facility.route_ids}` : ""}
          {access ? ` · ${access}` : ""}
          {parking && parkingGroup(facility) === "unverified" ? " · Check signs before parking" : ""}
          {parking ? ` · ${facility.parking_rate ?? "Price not listed"}` : ""}
        </div>
      </button>
    );
  }

  return (
    <section aria-label="Nearby facilities">
      {!selectedPlaceId ? (
        <p className="sal-muted">Choose a place to see how to get there.</p>
      ) : accessibilityState.status === "loading" ? (
        <p role="status">Looking for nearby stops and parking…</p>
      ) : accessibilityState.error || data?.status === "error" ? (
        <div role="alert" className="sal-alert">
          Travel information is temporarily unavailable.
          <button type="button" className="sal-btn" onClick={onReload}>Try again</button>
        </div>
      ) : data?.status === "invalid_coordinates" ? (
        <p className="sal-muted">This place has no map location, so nearby travel options are unavailable.</p>
      ) : data ? (
        <>
          <p className="sal-muted">
            {data.radius_m != null ? `Within ${data.radius_m} m · ` : ""}
            Distances are straight-line estimates.
          </p>
          <div className="sal-facility-groups">
            {groups.map(({ key, title, items, enabled }) => {
              const source = data.source_availability?.[key];
              const unavailable = source?.status === "error" || source?.status === "not_loaded" ||
                (data.status === "unavailable" && !source);
              return (
                <details className="sal-facility-group" key={key}
                  open={items.some((item) => item.facility_id === selectedFacilityId)}>
                  <summary>{title} <span>{items.length || ""}</span></summary>
                  {!enabled ? <p className="sal-muted">Hidden in map options.</p>
                    : unavailable ? <p className="sal-muted">{title} information is currently unavailable.</p>
                    : items.length === 0 ? <p className="sal-muted">None shown nearby.</p>
                    : <>
                      {key === "transit" && showProviderCredits ? <TransitCredit stops={items} /> : null}
                      <div className="sal-facility-list">
                        {items.map((item) => facilityRow(item, key === "car_parking"))}
                      </div>
                    </>}
                </details>
              );
            })}
          </div>
        </>
      ) : null}
    </section>
  );
}
