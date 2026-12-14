import type { AccessibilitySummary, NearbyFacilityRecord, ParkingLayerVisibility } from "./accessibility";

type ParkingGroup = "public" | "restricted" | "unverified";

export function parkingPrice(facility: NearbyFacilityRecord): string {
  if (facility.facility_type === "street_parking") return "Check signs for rates and times";
  if (facility.source_provenance?.price_conditions) return "Price varies. Check posted rates.";
  const rate = facility.parking_rate?.trim();
  if (rate && !/^(yes|no)$/i.test(rate)) return rate;
  if (facility.pricing_status === "paid") return "Paid parking · amount not listed";
  if (facility.pricing_status === "free") return "Free parking";
  if (facility.pricing_status === "free_with_validation") return "Free with validation";
  return "Parking price not listed";
}

export function parkingGroup(facility: NearbyFacilityRecord): ParkingGroup | null {
  const { access_status: access, verification_status: verification } = facility;
  if (access === "private" || access === "prohibited") return null;
  if (facility.facility_type === "street_parking" || facility.facility_type === "offstreet_parking_unknown" ||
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
  curbTotal?: number;
}

export function getVisibleFacilities(
  summary: AccessibilitySummary | null,
  visibility: ParkingLayerVisibility,
): VisibleFacilities {
  const parking = (summary?.car_parking ?? []).filter((facility) => eligibleParking(facility, {
    publicParking: visibility.showPublicPermissive,
    restricted: visibility.showRestrictedCustomer,
    unverified: facility.facility_type === "street_parking" ? !!visibility.showCurb : visibility.showUnverified,
  }));
  const curb = parking.filter((item) => item.facility_type === "street_parking")
    .sort((a, b) => a.distance_m - b.distance_m);
  const nearest = new Set(curb.slice(0, 100));
  return {
    transit: visibility.showTransitAndBike ? summary?.transit_stops ?? [] : [],
    bicycleParking: visibility.showTransitAndBike ? summary?.bicycle_parking ?? [] : [],
    ...(curb.length ? { curbTotal: summary?.street_total ?? curb.length } : {}),
    carParking: parking.filter((item) => item.facility_type !== "street_parking" || nearest.has(item)),
  };
}
