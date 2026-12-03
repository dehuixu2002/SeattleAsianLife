import { describe, expect, it, vi } from "vitest";
import {
  ApiClientError,
  HttpPlacesApiClient,
  MockPlacesApiClient,
  SIMULATED_ERROR_PLACE_ID,
  SIMULATED_ERROR_QUERY,
  createPlacesApiClient,
  resolveApiConfig,
} from "../src/api";
import {
  DISTANCE_CAVEAT,
  DISTANCE_UNIT,
  INSPECTION_DISCLAIMER,
} from "../src/types";

describe("resolveApiConfig and client factory", () => {
  it("defaults safely to mock mode when env vars are unset", () => {
    const config = resolveApiConfig({});
    expect(config.mode).toBe("mock");
    expect(config.apiBaseUrl).toBe("http://127.0.0.1:8000");

    const client = createPlacesApiClient({});
    expect(client.mode).toBe("mock");
  });

  it("switches to live mode and trims trailing slashes", () => {
    const config = resolveApiConfig({
      VITE_USE_MOCK_API: "false",
      VITE_API_BASE_URL: "http://localhost:8000///",
    });
    expect(config.mode).toBe("live");
    expect(config.apiBaseUrl).toBe("http://localhost:8000");
  });
});

describe("MockPlacesApiClient", () => {
  const client = new MockPlacesApiClient();

  it("matches individual tokens inside semicolon-separated cuisine tags", async () => {
    const noodles = await client.searchPlaces({ cuisine: "noodles" });
    expect(noodles.status).toBe("results");
    const ids = noodles.places.map((r) => r.place_id);
    expect(ids).toContain("sal_osm_node_900001");
    expect(ids).toContain("sal_syn_mikes_001");

    const bakery = await client.searchPlaces({ cuisine: "bakery" });
    expect(bakery.places.map((r) => r.place_id)).toEqual([
      "sal_syn_bakeshop_002",
    ]);
  });

  it("excludes null-price and over-budget places on max_price filter", async () => {
    const res = await client.searchPlaces({ keyword: "Chinese", max_price: 20 });
    const ids = res.places.map((p) => p.place_id);
    expect(ids).toContain("sal_osm_node_900001");
    expect(ids).toContain("sal_osm_node_900005");
    expect(ids).not.toContain("sal_osm_node_900004"); // null price
    expect(ids).not.toContain("sal_osm_node_900006"); // price 24 > 20
  });

  it("returns invalid_origin for mismatched or out-of-range coordinates", async () => {
    const mismatched = await client.searchPlaces({ origin_lat: 47.6 });
    expect(mismatched.status).toBe("invalid_origin");
    expect(mismatched.places).toEqual([]);

    const outOfRange = await client.searchPlaces({
      origin_lat: 95,
      origin_lon: -122.3,
    });
    expect(outOfRange.status).toBe("invalid_origin");
  });

  it("surfaces 3-group parking, partial source availability, empty, and invalid_coordinates cases", async () => {
    const fullDetail = await client.getPlaceDetail("sal_osm_node_900001");
    expect(fullDetail.inspection_summary.disclaimer).toBe(INSPECTION_DISCLAIMER);
    expect(fullDetail.accessibility_summary.distance_unit).toBe(DISTANCE_UNIT);
    expect(fullDetail.accessibility_summary.distance_caveat).toBe(
      DISTANCE_CAVEAT,
    );
    expect(
      fullDetail.accessibility_summary.car_parking.some(
        (f) => f.facility_type === "offstreet_parking_unknown",
      ),
    ).toBe(true);

    const partial = await client.getPlaceDetail("sal_syn_mikes_001");
    expect(partial.accessibility_summary.status).toBe("available");
    expect(
      partial.accessibility_summary.source_availability?.car_parking?.status,
    ).toBe("available");
    expect(
      partial.accessibility_summary.source_availability?.bicycle_parking?.status,
    ).toBe("not_loaded");

    // Unverified facilities hidden by default on accessibility endpoint query.
    const defaultParking = await client.getPlaceAccessibility(
      "sal_osm_node_900001",
      { mode: "driving" },
    );
    expect(
      defaultParking.car_parking.some(
        (f) => f.verification_status === "unverified",
      ),
    ).toBe(false);

    const withUnverified = await client.getPlaceAccessibility(
      "sal_osm_node_900001",
      { mode: "driving", include_unverified_parking: true },
    );
    expect(
      withUnverified.car_parking.some(
        (f) => f.verification_status === "unverified",
      ),
    ).toBe(true);

    const emptyAccess = await client.getPlaceAccessibility("sal_osm_node_900007");
    expect(emptyAccess.status).toBe("empty");
    expect(emptyAccess.car_parking).toEqual([]);

    const missingCoords = await client.getPlaceAccessibility(
      "sal_osm_node_900004",
    );
    expect(missingCoords.status).toBe("invalid_coordinates");
  });

  it("supports simulated error states and AbortSignal cancellation", async () => {
    await expect(
      client.searchPlaces({ keyword: SIMULATED_ERROR_QUERY }),
    ).rejects.toMatchObject({
      payload: { code: "SEARCH_BACKEND_ERROR", httpStatus: 503 },
    });

    await expect(
      client.getPlaceDetail(SIMULATED_ERROR_PLACE_ID),
    ).rejects.toMatchObject({
      payload: { code: "UPSTREAM_UNAVAILABLE", httpStatus: 503 },
    });

    const controller = new AbortController();
    controller.abort();
    await expect(
      client.searchPlaces({}, { signal: controller.signal }),
    ).rejects.toMatchObject({ name: "AbortError" });
  });
});

describe("HttpPlacesApiClient (offline mocked fetch)", () => {
  it("serializes query params cleanly and hits expected v1 endpoints", async () => {
    const mockFetch = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(
        JSON.stringify({
          status: "empty",
          places: [],
          total_count: 0,
          returned_count: 0,
          limit: 10,
          offset: 0,
          distance_unit: "meters",
          origin: [47.66, -122.31],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    const httpClient = new HttpPlacesApiClient(
      "http://127.0.0.1:8000/",
      mockFetch,
    );
    await httpClient.searchPlaces({
      cuisine: "chinese",
      max_price: 20,
      origin_lat: 47.66,
      origin_lon: -122.31,
      limit: 10,
    });

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const calledUrl = mockFetch.mock.calls[0]?.[0];
    expect(calledUrl).toBe(
      "http://127.0.0.1:8000/api/v1/places?cuisine=chinese&max_price=20&origin_lat=47.66&origin_lon=-122.31&limit=10",
    );
  });

  it("parses structured API error envelopes into ApiClientError", async () => {
    const mockFetch = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "PLACE_NOT_FOUND",
            message: "No place matches id missing_id.",
            details: [{ field: "place_id", reason: "not_found" }],
          },
        }),
        { status: 404, headers: { "Content-Type": "application/json" } },
      ),
    );

    const httpClient = new HttpPlacesApiClient(
      "http://127.0.0.1:8000",
      mockFetch,
    );

    try {
      await httpClient.getPlaceDetail("missing_id");
      expect.unreachable("Expected ApiClientError");
    } catch (err) {
      expect(err).toBeInstanceOf(ApiClientError);
      expect((err as ApiClientError).payload).toEqual({
        code: "PLACE_NOT_FOUND",
        message: "No place matches id missing_id.",
        details: [{ field: "place_id", reason: "not_found" }],
        httpStatus: 404,
      });
    }
  });
});
