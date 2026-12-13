import type { PlacesApiClient } from "./client";
import type { SearchPlacesParams, SearchResult } from "../types";
import { haversineMeters } from "./distance";

export async function searchMeetingPlaces(client: PlacesApiClient, params: SearchPlacesParams,
  signal: AbortSignal): Promise<SearchResult> {
  const { starts, offset = 0, limit = 5, ...filters } = params;
  const second = starts?.[1];
  if (!second) return {
    ...await client.searchPlaces({ ...filters, offset, limit }, { signal }), starts,
  };

  // Rank the complete candidate set before slicing the requested results page.
  const first = await client.searchPlaces({ ...filters, offset: 0, limit: 200 }, { signal });
  if (first.status !== "results") return { ...first, starts };
  const candidates = [...first.places];
  while (candidates.length < first.total_count) {
    const page = await client.searchPlaces({ ...filters, offset: candidates.length, limit: 200 }, { signal });
    if (!page.places.length || page.total_count !== first.total_count) throw new Error("Incomplete place search");
    candidates.push(...page.places);
  }
  const ranked = candidates.flatMap(place => {
    if (place.latitude == null || place.longitude == null || place.distance_m == null) return [];
    const secondDistance = haversineMeters(second.lat, second.lon, place.latitude, place.longitude);
    if (filters.max_distance_m != null && secondDistance > filters.max_distance_m) return [];
    return [{ ...place, distance_m: place.distance_m, secondDistance }];
  }).sort((a, b) =>
    Math.max(a.distance_m, a.secondDistance) - Math.max(b.distance_m, b.secondDistance) ||
    (a.distance_m + a.secondDistance) - (b.distance_m + b.secondDistance) ||
    a.place_id.localeCompare(b.place_id));
  const places = ranked.slice(offset, offset + limit);
  return { ...first, starts, places, status: ranked.length ? "results" : "empty",
    total_count: ranked.length, returned_count: places.length, limit, offset };
}
