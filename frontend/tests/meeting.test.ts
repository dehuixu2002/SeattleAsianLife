import { expect, it, vi } from "vitest";
import { MockPlacesApiClient } from "../src/api";
import { searchMeetingPlaces } from "../src/api/meeting";
import { SYNTHETIC_PLACES } from "../src/mocks/data";
import type { SearchResult } from "../src/types";

it("ranks both distances across API pages, then paginates and enforces both radii", async () => {
  const client = new MockPlacesApiClient();
  const starts = [{ label: "A", lat: 0, lon: 0 }, { label: "B", lat: 0.01, lon: 0 }];
  const records = [0, 0.005].map((lat, index) => ({
    ...SYNTHETIC_PLACES[0]!, place_id: String(index), latitude: lat, longitude: 0, distance_m: index * 556,
  }));
  vi.spyOn(client, "searchPlaces").mockImplementation(async params => ({
    status: "results", total_count: 2, places: [records[params?.offset ?? 0]!], distance_unit: "meters",
  } as SearchResult));
  const search = (offset: number, max_distance_m?: number) => searchMeetingPlaces(client,
    { starts, offset, limit: 1, origin_lat: 0, origin_lon: 0, max_distance_m }, new AbortController().signal);
  const first = await search(0);
  expect(first.places[0]?.place_id).toBe("1");
  expect(first.places[0]?.secondDistance).toBeCloseTo(556, 0);
  expect((await search(1)).places[0]?.place_id).toBe("0");
  expect((await search(0, 600)).total_count).toBe(1);
});
