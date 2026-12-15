import { bikeRackLabel } from "../common/displayAddress";
import { GuideIcon } from "../common/GuideIcon";
import {
  parkingGroup,
  parkingPrice,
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
    { key: "car_parking", title: "Parking", items: visibleFacilities.carParking.filter((item) => item.facility_type !== "street_parking"),
      enabled: parkingVisibility.showPublicPermissive || parkingVisibility.showRestrictedCustomer ||
        parkingVisibility.showUnverified },
  ] as const;

  function facilityRow(facility: NearbyFacilityRecord, parking: boolean) {
    const routeCount = new Set(facility.route_ids?.split(";").filter(Boolean)).size;
    const bike = facility.facility_type === "bicycle_rack";
    const access = facility.access_status === "customers"
      ? "Customers only" : facility.access_status === "permit" ? "Permit required" : null;
    return (
      <button key={facility.facility_id} type="button"
        className="sal-result-item"
        aria-pressed={selectedFacilityId === facility.facility_id}
        onClick={() => onSelectFacility(facility.facility_id)}>
        <span className="sal-stop-line"><strong>{bike ? bikeRackLabel(facility.name) : facility.name}</strong>
          <span>{Math.round(facility.distance_m)} m</span>
        </span>
        <div className="sal-muted">
          {routeCount > 0 && <div className="sal-routes">
            {routeCount} {routeCount === 1 ? "route" : "routes"} listed
          </div>}
          {bike && facility.capacity != null && <div>Capacity · {facility.capacity}</div>}
          {access && <div className="sal-access-note">{access} · Confirm this lot serves your destination.</div>}
          {parking && parkingGroup(facility) === "unverified" && <div className="sal-access-note">Check signs before parking</div>}
          {parking && parkingPrice(facility) !== "Parking price not listed" &&
            <div>{parkingPrice(facility)}</div>}
          {parking && facility.restrictions ? <div>{facility.restrictions}</div> : null}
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
            {parkingVisibility.showCurb && (
              <details className="sal-facility-group">
                <summary>Street segments · {Math.min(100, visibleFacilities.curbTotal ?? 0)} of {visibleFacilities.curbTotal ?? 0}</summary>
                <p>These are curb rules, not available spaces. Check posted signs and permit hours.</p>
                <div className="sal-facility-list">
                  {visibleFacilities.carParking.filter((item) => item.facility_type === "street_parking")
                    .map((item) => facilityRow(item, true))}
                </div>
              </details>
            )}
            {groups.map(({ key, title, items, enabled }) => {
              const source = data.source_availability?.[key];
              const unavailable = source?.status === "error" || source?.status === "not_loaded" ||
                (data.status === "unavailable" && !source);
              return (
                <details className="sal-facility-group" key={key}
                  open={items.some((item) => item.facility_id === selectedFacilityId)}>
                  <summary><GuideIcon name={key} />{title}
                    <span>{!enabled ? "Hidden" : unavailable ? "Unavailable" : items.length}</span>
                  </summary>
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
