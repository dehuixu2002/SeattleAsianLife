import { expect, it } from "vitest";
import { DEFAULT_PARKING_LAYER_VISIBILITY, getVisibleFacilities, type AccessibilitySummary } from "../src/types";

it("keeps the nearest 100 curb segments independent of unknown garages", () => {
  const curb = Array.from({ length: 105 }, (_, index) => ({
    facility_id: String(index), facility_type: "street_parking" as const,
    source_id: String(index), source: "synthetic", name: "Segment",
    latitude: 47.65, longitude: -122.31, distance_m: 105 - index,
  }));
  const summary: AccessibilitySummary = {
    place_id: "fixture", status: "available", radius_m: 500, distance_unit: "meters",
    distance_caveat: "Straight line", transit_stops: [], bicycle_parking: [],
    car_parking: [...curb, { ...curb[0]!, facility_id: "garage", facility_type: "parking_garage" }],
  };
  const layers = DEFAULT_PARKING_LAYER_VISIBILITY;
  expect(getVisibleFacilities(summary, layers).carParking).toHaveLength(0);
  expect(getVisibleFacilities(summary, { ...layers, showUnverified: true }).carParking).toHaveLength(1);
  const visible = getVisibleFacilities(summary, { ...layers, showCurb: true });
  expect(visible.curbTotal).toBe(105);
  expect(visible.carParking).toHaveLength(100);
  expect(Math.max(...visible.carParking.map((f) => f.distance_m))).toBe(100);
});
