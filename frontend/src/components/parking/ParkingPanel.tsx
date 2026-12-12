import { parkingGroup, type ParkingPanelProps } from "../../types";

export function ParkingPanel({ visibleFacilities, selectedFacilityId, onSelectFacility }: ParkingPanelProps) {
  const selected = [...visibleFacilities.carParking, ...visibleFacilities.transit, ...visibleFacilities.bicycleParking]
    .find((facility) => facility.facility_id === selectedFacilityId);
  if (!selected) return null;
  const parking = visibleFacilities.carParking.includes(selected);
  const group = parking ? parkingGroup(selected) : null;

  return (
    <section className="sal-panel" aria-label="Selected travel option">
      <div className="sal-selection-heading">
        <h3>{selected.name}</h3>
        <button type="button" className="sal-btn" onClick={() => onSelectFacility(null)}>Close</button>
      </div>
      {selected.address ? <p>{selected.address}</p> : null}
      {selected.operating_hours ? <p>{selected.operating_hours}</p> : null}
      {group === "unverified" ? <p>Check signs before parking here.</p> : null}
      {group === "restricted" ? <p>{selected.access_status === "permit" ? "Permit required" : "Customers only"}</p> : null}
      {parking ? <p>{selected.parking_rate ?? "Parking price not listed"}</p> : null}
      {selected.capacity != null ? <p>{selected.capacity} spaces recorded in the source data.</p> : null}
      <details className="sal-disclosure">
        <summary>Data source</summary>
        <p>{selected.source}</p>
        {selected.source_provenance?.notes ? <p>{selected.source_provenance.notes}</p> : null}
        {selected.conflict_details ? <p>The available sources disagree about this location.</p> : null}
      </details>
    </section>
  );
}
