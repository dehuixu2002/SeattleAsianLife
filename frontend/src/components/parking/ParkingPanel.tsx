import { FacilityDirections } from "../common/FacilityDirections";
import { bikeRackLabel } from "../common/displayAddress";
import { parkingGroup, parkingPrice, type ParkingPanelProps } from "../../types";

export function ParkingPanel({ visibleFacilities, selectedFacilityId, onSelectFacility }: ParkingPanelProps) {
  const selected = [...visibleFacilities.carParking, ...visibleFacilities.transit, ...visibleFacilities.bicycleParking]
    .find((facility) => facility.facility_id === selectedFacilityId);
  if (!selected) return null;
  const parking = visibleFacilities.carParking.includes(selected);
  const bike = selected.facility_type === "bicycle_rack";
  const group = parking ? parkingGroup(selected) : null;
  const evidenceUrl = selected.source_provenance?.verification_url;

  return (
    <section className="sal-panel" aria-label="Selected travel option">
      <span className="sal-place-kicker">
        {bike ? "Bike rack" : parking ? "Parking" : "Transit stop"} · {Math.round(selected.distance_m)} m
      </span>
      <div className="sal-selection-heading">
        <h3>{bike ? bikeRackLabel(selected.name) : selected.name}</h3>
        <button type="button" className="sal-btn" onClick={() => onSelectFacility(null)}>Close</button>
      </div>
      {bike && bikeRackLabel(selected.name) !== selected.name &&
        <p className="sal-muted">{selected.name}</p>}
      {selected.address ? <p>{selected.address}</p> : null}
      {selected.operating_hours ? <p>{selected.operating_hours}</p> : null}
      {selected.restrictions ? <p>{selected.restrictions}</p> : null}
      {selected.source_provenance?.access_conditions ? (
        <p>Parking eligibility varies by time or conditions. Check posted signs.</p>
      ) : group === "unverified" ? <p>Check signs before parking here.</p> : null}
      {group === "restricted" ? <p>{selected.access_status === "permit" ? "Permit required" : "Customers only"}</p> : null}
      {parking ? <p>{parkingPrice(selected)}</p> : null}
      {selected.capacity != null ? <p>{selected.capacity} spaces recorded in the source data.</p> : null}
      <FacilityDirections facility={selected} />
      {parking && <p className="sal-muted">Directions lead to the mapped point. Check the entrance and posted restrictions.</p>}
      <details className="sal-disclosure">
        <summary>Data source</summary>
        <p>{selected.source}</p>
        {selected.route_ids && <div className="sal-routes">Route IDs
          {selected.route_ids.split(";").map((id, i) => <span key={i}>{id}</span>)}
        </div>}
        {selected.source_provenance?.notes ? <p>{selected.source_provenance.notes}</p> : null}
        {evidenceUrl && /^https:\/\//i.test(evidenceUrl) ? (
          <p><a href={evidenceUrl}>Operator parking information</a></p>
        ) : null}
        {selected.conflict_details ? <p>The available sources disagree about this location.</p> : null}
      </details>
    </section>
  );
}
