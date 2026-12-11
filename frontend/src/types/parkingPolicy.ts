import type { AccessibilitySummary, NearbyFacilityRecord, ParkingLayerVisibility } from "./accessibility";

type ParkingGroup = "public" | "restricted" | "unverified";

export function parkingGroup(facility: NearbyFacilityRecord): ParkingGroup | null {
  const { access_status: access, verification_status: verification } = facility;
  if (access === "private" || access === "prohibited") return null;
  if (facility.facility_type === "offstreet_parking_unknown" ||
    !access || access === "unknown" || !verification ||
    verification === "unverified" || verification === "conflict_flagged") return "unverified";
  return access === "customers" || access === "permit" ? "restricted" : "public";
}

/** Shared eligibility for both request flags and the visible UI layers. */
export function eligibleParking(
  facility: NearbyFacilityRecord,
  { publicParking = true, restricted = true, unverified = false } = {},
): boolean {
  const group = parkingGroup(facility);
  return group !== null &&
    (group === "public" ? publicParking : group === "restricted" ? restricted : unverified) &&
    (restricted || (facility.access_status !== "customers" && facility.access_status !== "permit"));
}

export interface VisibleFacilities {
  transit: NearbyFacilityRecord[];
  bicycleParking: NearbyFacilityRecord[];
  carParking: NearbyFacilityRecord[];
}

export function getVisibleFacilities(
  summary: AccessibilitySummary | null,
  visibility: ParkingLayerVisibility,
): VisibleFacilities {
  return {
    transit: visibility.showTransitAndBike ? summary?.transit_stops ?? [] : [],
    bicycleParking: visibility.showTransitAndBike ? summary?.bicycle_parking ?? [] : [],
    carParking: (summary?.car_parking ?? []).filter((facility) => eligibleParking(facility, {
      publicParking: visibility.showPublicPermissive,
      restricted: visibility.showRestrictedCustomer,
      unverified: visibility.showUnverified,
    })),
  };
}
