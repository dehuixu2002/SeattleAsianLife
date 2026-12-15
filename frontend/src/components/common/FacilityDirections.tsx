import type { NearbyFacilityRecord } from "../../types";

export function FacilityDirections({ facility }: { facility: NearbyFacilityRecord }) {
  const { latitude, longitude, facility_type: type } = facility;
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude) ||
      Math.abs(latitude) > 90 || Math.abs(longitude) > 180) return null;
  const travelmode = type === "bicycle_rack" ? "bicycling"
    : type === "bus_stop" || type === "light_rail_station" ? "walking" : "driving";
  const query = new URLSearchParams({ api: "1", destination: `${latitude},${longitude}`, travelmode });
  return <a className="sal-facility-directions" target="_blank" rel="noopener noreferrer"
    href={`https://www.google.com/maps/dir/?${query}`}>
    Get directions <span aria-hidden="true">↗</span>
  </a>;
}
