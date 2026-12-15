import { describe, expect, it, vi } from "vitest";
import {
  ApiClientError,
  HttpPlacesApiClient,
  MockPlacesApiClient,
  SIMULATED_ERROR_PLACE_ID,
  SIMULATED_ERROR_QUERY,
  type PlacesApiClient,
  createPlacesApiClient,
  resolveApiConfig,
} from "../src/api";
import { SYNTHETIC_ACCESSIBILITY_SUMMARIES, SYNTHETIC_PLACES } from "../src/mocks/data";
import {
  DATA_SOURCE_KEYS,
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

  it("excludes city-only keyword matches, like the shared Python search", async () => {
    expect(SYNTHETIC_PLACES.every((place) => place.city === "Seattle")).toBe(true);
    await expect(client.searchPlaces({ keyword: "Seattle" })).resolves.toMatchObject({
      status: "empty", total_count: 0, places: [],
    });
  });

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

  it.each([
    { origin_lat: 47.6 },
    { origin_lat: 95, origin_lon: -122.3 },
    { origin_lat: NaN, origin_lon: 0 },
    { origin_lat: 0, origin_lon: Infinity },
    { max_price: -1 },
    { max_distance_m: 0 },
    { origin_lat: 0, origin_lon: 0, max_distance_m: -1 },
    { origin_lat: 0, origin_lon: 0, max_distance_m: 50001 },
    { limit: 0 }, { limit: 1.5 }, { limit: 201 }, { offset: -1 }, { offset: Infinity },
  ])("rejects invalid REST search parameters %j with a 422", async (params) => {
    await expect(client.searchPlaces(params)).rejects.toMatchObject({
      payload: { code: "INVALID_QUERY_PARAMETERS", httpStatus: 422, details: expect.any(Array) },
    });
  });

  it("uses full precision near the Python distance boundary and normalizes cuisine tokens", async () => {
    const place = SYNTHETIC_PLACES[0]!;
    const origin = {
      origin_lat: place.latitude! + 0.0001, origin_lon: place.longitude!,
      cuisine: "  ＮＯＯＤＬＥＳ  ",
    };
    const result = await client.searchPlaces({ ...origin, max_distance_m: 11.1197 });
    expect(result.places.map(({ place_id }) => place_id)).toEqual([place.place_id]);
    expect(result.places[0]?.distance_m).toBeCloseTo(11.119492664, 8);
    expect((await client.searchPlaces({ ...origin, max_distance_m: 11.1194 })).status).toBe("empty");
  });

  it("surfaces 3-group parking, partial source availability, empty, and invalid_coordinates cases", async () => {
    const fullDetail = await client.getPlaceDetail("sal_osm_node_900001");
    expect(fullDetail.inspection_summary.disclaimer).toBe(INSPECTION_DISCLAIMER);
    expect(fullDetail.accessibility_summary?.distance_unit).toBe(DISTANCE_UNIT);
    expect(fullDetail.accessibility_summary?.distance_caveat).toBe(
      DISTANCE_CAVEAT,
    );
    expect(
      fullDetail.accessibility_summary?.car_parking.some(
        (f) => f.facility_type === "offstreet_parking_unknown",
      ),
    ).toBe(false);

    const partial = await client.getPlaceDetail("sal_syn_mikes_001");
    expect(partial.accessibility_summary?.status).toBe("available");
    expect(
      partial.accessibility_summary?.source_availability?.car_parking?.status,
    ).toBe("available");
    expect(
      partial.accessibility_summary?.source_availability?.bicycle_parking?.status,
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

  it("recounts the driving and zero-radius responses and preserves source failures", async () => {
    const placeId = "sal_osm_node_900001";
    const driving = await client.getPlaceAccessibility(placeId, { mode: "driving" });
    expect(driving.transit_stops).toHaveLength(0);
    expect(driving.source_availability).toMatchObject({
      transit: { status: "empty", nearby_count: 0, message: expect.stringContaining("skipped") },
      bicycle_parking: { status: "empty", nearby_count: 0 },
      car_parking: { status: "available", nearby_count: driving.car_parking.length },
    });
    const empty = await client.getPlaceAccessibility(placeId, { radius_m: 0 });
    expect(empty.status).toBe("empty");
    expect(Object.values(empty.source_availability ?? {}).map((item) => item.nearby_count)).toEqual([0, 0, 0]);
    const unavailable = await client.getPlaceAccessibility("sal_osm_node_900006", { mode: "driving" });
    expect(unavailable.status).toBe("unavailable");
    expect(unavailable.source_availability?.car_parking).toMatchObject({ status: "not_loaded" });
    const dataStatus = await client.getDataStatus();
    expect(dataStatus.sources.map(({ source_key }) => source_key)).toEqual(DATA_SOURCE_KEYS);
    expect(dataStatus.sources.find(({ source_key }) => source_key === "seattle_street")?.status).toBe("error");
    expect((await client.getHealth()).api_version).toBe("v1");
  });

  it.each([-1, Infinity, NaN, 5001])("rejects accessibility radius %s", async (radius_m) => {
    await expect(client.getPlaceAccessibility("sal_osm_node_900001", { radius_m })).rejects.toMatchObject({
      payload: { httpStatus: 422 },
    });
  });

  it("excludes private and prohibited facilities even after both parking opt-ins", async () => {
    const base = SYNTHETIC_ACCESSIBILITY_SUMMARIES.sal_syn_mikes_001!;
    const garage = base.car_parking.find(({ access_status }) => access_status === "customers")!;
    const injected = [
      { ...garage, facility_id: "private", access_status: "private" as const },
      { ...garage, facility_id: "prohibited", access_status: "prohibited" as const },
    ];
    base.car_parking.push(...injected);
    try {
      const getParking = async (restricted: boolean, unverified: boolean) =>
        (await client.getPlaceAccessibility(base.place_id, {
          include_restricted_parking: restricted, include_unverified_parking: unverified,
        })).car_parking.map(({ facility_id }) => facility_id);
      expect(await getParking(true, true)).toEqual(["fac_syn_cid_unknown_109", "fac_sea_gar_105"]);
      expect(await getParking(false, true)).toEqual(["fac_syn_cid_unknown_109"]);
      expect(await getParking(false, false)).toEqual([]);
    } finally {
      base.car_parking.splice(-injected.length);
    }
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
      "http://127.0.0.1:8000/api/v1/places/search",
    );
    const init = mockFetch.mock.calls[0]?.[1];
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({
      cuisine: "chinese", max_price: 20, origin_lat: 47.66, origin_lon: -122.31, limit: 10,
    });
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

describe("HTTP boundary regression contract", () => {
  const mock = new MockPlacesApiClient();

  it.each([
    [undefined, "http://127.0.0.1:8000"],
    ["", ""],
    ["/", ""],
    ["/api/", ""],
    ["/api/v1///", ""],
    ["https://api.example.org/", "https://api.example.org"],
    ["http://api", "http://api"],
    ["http://api/api/v1", "http://api"],
    ["https://api.example.org/api/v1/", "https://api.example.org"],
    ["/gateway/api/", "/gateway"],
  ])("adds exactly one API prefix for %s", async (configured, expectedBase) => {
    const config = resolveApiConfig({ VITE_USE_MOCK_API: "false", VITE_API_BASE_URL: configured });
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(Response.json(await mock.getHealth()));
    await new HttpPlacesApiClient(config.apiBaseUrl, fetchImpl).getHealth();
    expect(fetchImpl).toHaveBeenCalledWith(`${expectedBase}/api/v1/health`, expect.any(Object));
  });

  it("leaves the default fetch receiver intact", async () => {
    const response = Response.json(await mock.getHealth());
    vi.stubGlobal("fetch", function (this: unknown) {
      expect(this).toBe(globalThis);
      return Promise.resolve(response);
    });
    try {
      expect(await new HttpPlacesApiClient("/api").getHealth()).toMatchObject({ api_version: "v1" });
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("encodes Unicode, omits unset fields, and passes zero, false, and the signal", async () => {
    const fetchImpl = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(Response.json(await mock.searchPlaces()))
      .mockResolvedValueOnce(Response.json(await mock.getPlaceAccessibility("sal_osm_node_900001")));
    const client = new HttpPlacesApiClient("/api/v1/", fetchImpl);
    const { signal } = new AbortController();
    await client.searchPlaces({ keyword: " 茶 & 咖啡 ", max_price: 0, offset: 0 }, { signal });
    await client.getPlaceAccessibility("街/A #1", {
      radius_m: 0, include_restricted_parking: false, include_unverified_parking: false,
    }, { signal });
    expect(fetchImpl).toHaveBeenNthCalledWith(1,
      "/api/v1/places/search",
      expect.objectContaining({ signal, method: "POST", cache: "no-store",
        body: JSON.stringify({keyword: "茶 & 咖啡", max_price: 0, offset: 0}) }));
    expect(fetchImpl).toHaveBeenNthCalledWith(2,
      "/api/v1/places/%E8%A1%97%2FA%20%231/accessibility?radius_m=0&include_restricted_parking=false&include_unverified_parking=false",
      expect.objectContaining({ signal }));
  });

  it("sends the radius and restricted-lot opt-in when free parking is the only requirement", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json(await mock.searchPlaces()));
    const client = new HttpPlacesApiClient("", fetchImpl);
    await client.searchPlaces({ free_parking: true, facility_radius_m: 50, include_restricted_parking: true });
    const [url, init] = fetchImpl.mock.calls[0]!;
    expect(init?.method).toBe("GET");
    expect(Object.fromEntries(new URL(String(url), "http://localhost").searchParams)).toEqual({
      free_parking: "true", facility_radius_m: "50", include_restricted_parking: "true",
    });
  });

  it("keeps facility options in JSON even when parking is an additional requirement", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json(await mock.searchPlaces()));
    const client = new HttpPlacesApiClient("", fetchImpl);
    await client.searchPlaces({
      required_facility: "transit", additional_facilities: ["verified_parking"],
      facility_radius_m: 50, include_restricted_parking: true,
    });
    const [url, init] = fetchImpl.mock.calls[0]!;
    expect(url).toBe("/api/v1/places/search");
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({
      required_facility: "transit", additional_facilities: ["verified_parking"],
      facility_radius_m: 50, include_restricted_parking: true,
    });
  });

  it("keeps a zero radius for additional facilities alone and omits unrelated parking options", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json(await mock.searchPlaces()));
    const client = new HttpPlacesApiClient("", fetchImpl);
    await client.searchPlaces({
      additional_facilities: ["bicycle_parking"], facility_radius_m: 0, include_restricted_parking: true,
    });
    expect(JSON.parse(String(fetchImpl.mock.calls[0]?.[1]?.body))).toEqual({
      additional_facilities: ["bicycle_parking"], facility_radius_m: 0,
    });
  });

  it("checks successful response structures at each endpoint through its client method", async () => {
    const placeId = "sal_osm_node_900001";
    const search = await mock.searchPlaces();
    const detail = await mock.getPlaceDetail(placeId);
    const inspections = await mock.getPlaceInspections(placeId);
    const access = await mock.getPlaceAccessibility(placeId);
    const dataStatus = await mock.getDataStatus();
    const endpoints: Array<[(client: PlacesApiClient) => Promise<unknown>, unknown, unknown]> = [
      [(client) => client.searchPlaces(), search, { status: "results", total_count: 1 }],
      [(client) => client.getPlaceDetail(placeId), { ...detail, accessibility_summary: null },
        { ...detail, place: { ...detail.place, longitude: "west" } }],
      [(client) => client.getPlaceInspections(placeId), inspections, { ...inspections, latest_inspection: false }],
      [(client) => client.getPlaceAccessibility(placeId), access, { ...access, car_parking: null }],
      [(client) => client.getHealth(), await mock.getHealth(), { status: "ok" }],
      [(client) => client.getDataStatus(), dataStatus, { ...dataStatus, sources: [{ source_key: "transportation" }] }],
    ];
    for (const [request, valid, invalid] of endpoints) {
      const fetchImpl = vi.fn<typeof fetch>()
        .mockResolvedValueOnce(Response.json(valid))
        .mockResolvedValueOnce(Response.json(invalid));
      const client = new HttpPlacesApiClient("", fetchImpl);
      await expect(request(client)).resolves.toEqual(JSON.parse(JSON.stringify(valid)));
      await expect(request(client)).rejects.toMatchObject({ payload: { code: "INVALID_RESPONSE", httpStatus: 200 } });
    }
  });

  it("normalizes invalid JSON, malformed errors, transport failures and aborts", async () => {
    const abort = new DOMException("Cancelled", "AbortError");
    const fetchImpl = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(new Response("{"))
      .mockResolvedValueOnce(new Response("<html>unavailable</html>", { status: 503 }))
      .mockResolvedValueOnce(Response.json({ error: { code: "BAD", message: "Error", details: "invalid" } }, { status: 422 }))
      .mockResolvedValueOnce(Response.json({ error: { code: "BAD", message: false } }, { status: 422 }))
      .mockRejectedValueOnce(new TypeError("Network offline"))
      .mockRejectedValueOnce(abort);
    const client = new HttpPlacesApiClient("", fetchImpl);
    for (const code of ["INVALID_RESPONSE", "HTTP_503", "HTTP_422", "HTTP_422", "NETWORK_ERROR"]) {
      await expect(client.getHealth()).rejects.toMatchObject({ payload: { code } });
    }
    await expect(client.getHealth()).rejects.toBe(abort);
  });
});

describe("Explicit null and serialized Python output compatibility", () => {
  it("accepts explicit JSON null on Pydantic optional nullable fields and rejects invalid types or missing required fields", async () => {
    const mock = new MockPlacesApiClient();
    const baseDetail = await mock.getPlaceDetail("sal_osm_node_900001");
    const baseAccess = await mock.getPlaceAccessibility("sal_osm_node_900001");
    const baseInspections = await mock.getPlaceInspections("sal_osm_node_900001");

    const validNullPayloads: Array<[(c: PlacesApiClient) => Promise<unknown>, unknown]> = [
      // Serialized empty search_places with Pydantic explicit null optionals
      [
        (c) => c.searchPlaces({ keyword: "none" }),
        {
          status: "empty",
          total_count: 0,
          places: [],
          distance_unit: "meters",
          returned_count: null,
          limit: null,
          offset: null,
          origin: null,
          distance_caveat: null,
          message: null,
        },
      ],
      // Actual serialized Python search_places output shape (omitted message/pagination, distance_m present)
      [
        (c) => c.searchPlaces({ keyword: "Chinese", max_price: 20 }),
        {
          status: "results",
          total_count: 1,
          distance_unit: "meters",
          origin: [47.6559, -122.3095],
          distance_caveat: DISTANCE_CAVEAT,
          places: [
            {
              place_id: "sal_osm_node_900001",
              name: "SYNTHETIC: U-District Noodle House",
              category: "restaurant",
              cuisine: "chinese",
              address: "4120 University Way NE",
              city: "Seattle",
              zip_code: "98105",
              latitude: 47.6578,
              longitude: -122.3131,
              price: 15.0,
              website: "https://example.invalid/noodle",
              opening_hours: "Mo-Su 11:00-21:30",
              source: "OpenStreetMap",
              source_id: "osm:node/900001",
              updated_at: "2026-11-20T00:00:00Z",
              distance_m: 342.54347133300166,
            },
          ],
        },
      ],
      // Accessibility with explicit null message, mode, destination, and category.message
      [
        (c) => c.getPlaceAccessibility("sal_osm_node_900007"),
        {
          ...baseAccess,
          status: "empty",
          destination: null,
          mode: null,
          transit_stops: [],
          bicycle_parking: [],
          car_parking: [],
          message: null,
          source_availability: {
            transit: { status: "empty", record_count: 2, nearby_count: 0, message: null },
            bicycle_parking: { status: "empty", record_count: 1, nearby_count: 0, message: null },
            car_parking: { status: "empty", record_count: 3, nearby_count: 0, message: null },
          },
        },
      ],
      // Accessibility invalid_coordinates output with source_availability: null
      [
        (c) => c.getPlaceAccessibility("sal_osm_node_900004"),
        {
          place_id: "sal_osm_node_900004",
          status: "invalid_coordinates",
          radius_m: 500.0,
          distance_unit: "meters",
          distance_caveat: DISTANCE_CAVEAT,
          destination: null,
          mode: null,
          transit_stops: [],
          bicycle_parking: [],
          car_parking: [],
          message: "Destination coordinates are invalid or missing.",
          source_availability: null,
        },
      ],
      // Inspections with explicit null optional fields
      [
        (c) => c.getPlaceInspections("sal_osm_node_900001"),
        {
          ...baseInspections,
          establishment_id: null,
          latest_inspection: null,
          message: null,
          error_detail: null,
        },
      ],
      // PlaceDetailSummary with explicit null optional accessibility_summary, map_url, directions_url
      [
        (c) => c.getPlaceDetail("sal_osm_node_900001"),
        {
          ...baseDetail,
          inspection_summary: {
            ...baseDetail.inspection_summary,
            establishment_id: null,
            message: null,
            error_detail: null,
          },
          accessibility_summary: null,
          map_url: null,
          directions_url: null,
        },
      ],
    ];

    for (const [invoke, payload] of validNullPayloads) {
      const fetchImpl = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json(payload));
      const client = new HttpPlacesApiClient("", fetchImpl);
      await expect(invoke(client)).resolves.toEqual(payload);
    }

    // Invalid types or null on required non-nullable fields must still fail validation
    const invalidPayloads: Array<[(c: PlacesApiClient) => Promise<unknown>, unknown]> = [
      [(c) => c.searchPlaces(), { status: "results", total_count: 0, distance_unit: "meters" }], // missing places
      [(c) => c.searchPlaces(), { status: null, total_count: 0, places: [], distance_unit: "meters" }], // null required status
      [(c) => c.searchPlaces(), { status: "empty", total_count: -1, places: [], distance_unit: "meters" }], // negative count
      [(c) => c.searchPlaces(), { status: "empty", total_count: 0, places: [], distance_unit: "meters", origin: "bad" }],
      [(c) => c.getPlaceAccessibility("p"), { ...baseAccess, distance_caveat: null }], // required non-nullable
      [(c) => c.getPlaceInspections("p"), { ...baseInspections, disclaimer: null }], // required non-nullable
      [(c) => c.getPlaceDetail("p"), { ...baseDetail, missing_fields: null }], // required array
    ];

    for (const [invoke, payload] of invalidPayloads) {
      const fetchImpl = vi.fn<typeof fetch>().mockResolvedValueOnce(Response.json(payload));
      const client = new HttpPlacesApiClient("", fetchImpl);
      await expect(invoke(client)).rejects.toMatchObject({
        payload: { code: "INVALID_RESPONSE", httpStatus: 200 },
      });
    }
  });

  it("filters by required_facility in MockPlacesApiClient and forwards it in HttpPlacesApiClient", async () => {
    const mock = new MockPlacesApiClient();
    const parked = await mock.searchPlaces({ required_facility: "verified_parking" });
    expect(parked.status).toBe("results");
    expect(parked.total_count).toBeGreaterThan(0);
    expect(parked.total_count).toBeLessThan((await mock.searchPlaces()).total_count);

    const mockFetch = vi.fn<typeof fetch>().mockResolvedValueOnce(
      Response.json(parked, { status: 200, headers: { "Content-Type": "application/json" } }),
    );
    const http = new HttpPlacesApiClient("http://127.0.0.1:8000", mockFetch);
    await http.searchPlaces({ required_facility: "verified_parking", facility_radius_m: 500 });
    expect(mockFetch.mock.calls[0]?.[0]).toBe(
      "http://127.0.0.1:8000/api/v1/places?required_facility=verified_parking&facility_radius_m=500",
    );
  });
});
