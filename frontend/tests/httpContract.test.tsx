import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { HttpPlacesApiClient, type PlacesApiClient } from "../src/api";
import { DISTANCE_CAVEAT, INSPECTION_DISCLAIMER } from "../src/types";

// Wire fixtures independent of MockPlacesApiClient. The event uses the shape
// returned by PR #36's get_inspection_history for the shared synthetic data.
const placeId = "sal_osm_node_900001";
const place = {
  place_id: placeId,
  name: "Synthetic contract restaurant",
  category: "restaurant",
  cuisine: "japanese;sushi;dim_sum",
  source: "OpenStreetMap",
  source_id: "node/900001",
  distance_m: 10,
};
const search = { status: "results", places: [place], total_count: 1, distance_unit: "meters" };
const source = "Public Health - Seattle & King County";
const event = {
  inspection_id: "PFE-SYN-1001__PFE-SER-2026-01__0",
  establishment_id: "PFE-SYN-1001",
  inspection_serial_num: "PFE-SER-2026-01",
  business_name: "SYNTHETIC: U-DISTRICT NOODLE HOUSE",
  inspection_date: "2026-08-14",
  inspection_result: "Satisfactory",
  inspection_closed_business: "Yes",
  source,
  zip_code: "98105",
  inspection_score: 10,
  violations: [
    { violation_type: "RED", violation_description: "Synthetic cold holding note", violation_points: 5 },
    { violation_type: "BLUE", violation_description: "Synthetic surface note", violation_points: 5 },
  ],
};
const identity = {
  place_id: placeId, status: "available", match_status: "confirmed",
  source, disclaimer: INSPECTION_DISCLAIMER,
};
const inspections = { ...identity, establishment_id: event.establishment_id, inspections: [event] };
const legacyGarage = {
  facility_id: "legacy-garage",
  facility_type: "parking_garage",
  name: "Legacy garage",
  latitude: 47.65,
  longitude: -122.31,
  source: "City of Seattle / SDOT",
  source_id: "synthetic-garage",
  distance_m: 25,
  capacity: 30,
  parking_rate: "yes",
  pricing_status: "paid",
};
const accessibility = {
  place_id: placeId, status: "available", radius_m: 500,
  distance_unit: "meters", distance_caveat: DISTANCE_CAVEAT,
  transit_stops: [], bicycle_parking: [], car_parking: [legacyGarage],
};
const detail = { place, inspection_summary: { ...identity, latest_inspection: event }, missing_fields: [] };
const dataStatus = { status: "ready", sources: [], generated_at: "2026-12-03T00:00:00Z", caveat: "Fixture data" };

type Invoke = (client: PlacesApiClient) => Promise<unknown>;
type Payload = Record<string, unknown>;

const cases: Array<{
  name: string;
  invoke: Invoke;
  omitted: Payload;
  nullable: Payload;
  valid: Payload;
  invalid: Payload;
  missing: Payload;
}> = [
  {
    name: "search",
    invoke: (client) => client.searchPlaces(),
    omitted: search,
    nullable: { ...search, origin: null, message: null, distance_caveat: null, returned_count: null, limit: null, offset: null },
    valid: { ...search, origin: [47.65, -122.31], message: "Found a place", distance_caveat: DISTANCE_CAVEAT, returned_count: 1, limit: 50, offset: 0 },
    invalid: { ...search, origin: [47.65, "west"] },
    missing: { ...search, places: undefined },
  },
  {
    name: "inspection history",
    invoke: (client) => client.getPlaceInspections(placeId),
    omitted: { ...identity, inspections: [event] },
    nullable: {
      ...identity, status: "uncertain", match_status: "uncertain", inspections: [],
      establishment_id: null, latest_inspection: null, message: null, error_detail: null,
    },
    valid: { ...inspections, latest_inspection: event, message: "Official record" },
    invalid: { ...inspections, inspections: [{ ...event, zip_code: 98105 }] },
    missing: { ...inspections, inspections: undefined },
  },
  {
    name: "accessibility",
    invoke: (client) => client.getPlaceAccessibility(placeId),
    omitted: accessibility,
    nullable: {
      ...accessibility, status: "invalid_coordinates", radius_m: null, destination: null,
      mode: null, message: null, source_availability: null, car_parking: [],
    },
    valid: {
      ...accessibility, destination: [47.65, -122.31], mode: "driving", message: "Garage nearby",
      source_availability: { car_parking: { status: "available", nearby_count: 1, record_count: 1, message: null } },
    },
    invalid: {
      ...accessibility,
      source_availability: { car_parking: { status: "available", nearby_count: 1, record_count: 1, message: 2 } },
    },
    missing: { ...accessibility, radius_m: undefined },
  },
  {
    name: "place detail with inspection summary",
    invoke: (client) => client.getPlaceDetail(placeId),
    omitted: detail,
    nullable: {
      ...detail, accessibility_summary: null, directions_url: null, map_url: null,
      inspection_summary: {
        ...identity, status: "uncertain", match_status: "uncertain",
        latest_inspection: null, establishment_id: null, message: null, error_detail: null,
      },
    },
    valid: { ...detail, accessibility_summary: accessibility, map_url: "https://example.invalid/map" },
    invalid: { ...detail, inspection_summary: { ...identity, latest_inspection: [] } },
    missing: { ...detail, inspection_summary: { ...identity } },
  },
];

describe("Independent REST v1 response fixtures", () => {
  it.each(cases)("reads omitted, null and populated optional fields for $name", async ({
    invoke, omitted, nullable, valid,
  }) => {
    for (const payload of [omitted, nullable, valid]) {
      const client = new HttpPlacesApiClient("/api", async () => Response.json(payload));
      await expect(invoke(client)).resolves.toEqual(payload);
    }
  });

  it.each(cases)("rejects wrong types and missing required fields for $name", async ({
    invoke, invalid, missing,
  }) => {
    for (const payload of [invalid, missing]) {
      const client = new HttpPlacesApiClient("/api", async () => Response.json(payload));
      await expect(invoke(client)).rejects.toMatchObject({
        payload: { code: "INVALID_RESPONSE", httpStatus: 200 },
      });
    }
  });
});

function renderHttpApp(detailResponse: Payload = detail) {
  const fetchImpl = vi.fn<typeof fetch>(async (input) => {
    const url = new URL(String(input), "https://example.invalid");
    switch (url.pathname) {
      case "/api/v1/data-status": return Response.json(dataStatus);
      case "/api/v1/places/search":
      case "/api/v1/places": return Response.json(search);
      case `/api/v1/places/${placeId}`: return Response.json(detailResponse);
      case `/api/v1/places/${placeId}/inspections`: return Response.json(inspections);
      case `/api/v1/places/${placeId}/accessibility`: return Response.json(accessibility);
      default: throw new Error(`Unexpected request path ${url.pathname}`);
    }
  });
  render(<App apiClient={new HttpPlacesApiClient("/api", fetchImpl)} />);
  return fetchImpl;
}

it("submits one complete cuisine token from the input without rewriting its displayed text", async () => {
  const user = userEvent.setup();
  const fetchImpl = renderHttpApp();
  await screen.findByText(place.name);

  await user.click(screen.getByText("More filters", { exact: true }));
  const input = screen.getByLabelText("Cuisine");
  for (const [typed, expected] of [
    ["Bubble tea", "bubble_tea"], ["sushi", "sushi"], ["Dim  sum", "dim_sum"], ["dim_sum", "dim_sum"], ["sushi;japanese", "sushi;japanese"],
  ] as const) {
    await user.clear(input);
    await user.type(input, typed);
    await user.click(screen.getByRole("button", { name: "Search" }));
    const url = new URL(String(fetchImpl.mock.lastCall?.[0]), "https://example.invalid");
    expect(url.pathname).toBe("/api/v1/places/search");
    expect(url.search).toBe("");
    expect(JSON.parse(String(fetchImpl.mock.lastCall?.[1]?.body)).cuisine).toBe(expected);
    expect(input).toHaveValue(typed);
  }
});

it("renders a legal PR #36 inspection and keeps legacy parking unavailable until opt-in", async () => {
  const user = userEvent.setup();
  const fetchImpl = renderHttpApp();
  await user.click(await screen.findByText(place.name));

  await user.click(screen.getByText("Food inspections", { exact: true }));
  const history = within(screen.getByRole("region", { name: "Inspection history" }));
  expect(await history.findByText(event.business_name)).toBeVisible();
  await history.findByText(/1 visit/);
  expect(history.getByText("Closed at this inspection")).toBeVisible();
  expect(history.getByText(INSPECTION_DISCLAIMER)).toBeInTheDocument();

  const map = within(screen.getByRole("region", { name: "Seattle discovery map" }));
  await user.click(map.getByRole("button", { name: "Getting there" }));
  const accessibilityPanel = within(screen.getByRole("region", { name: "Nearby facilities" }));
  await accessibilityPanel.findByText("Parking", { exact: true });
  expect(accessibilityPanel.queryByRole("button", { name: /Legacy garage/ })).toBeNull();
  expect(fetchImpl.mock.calls.some(([url]) => String(url).includes("include_unverified_parking=false"))).toBe(true);

  await user.click(map.getByText("Map options", { exact: true }));
  const toggle = map.getByLabelText("Parking that needs verification");
  await user.click(toggle);
  const garage = await map.findByRole("button", { name: /Legacy garage.*Unverified/ });
  expect(fetchImpl.mock.calls.some(([url]) => String(url).includes("include_unverified_parking=true"))).toBe(true);
  garage.focus();
  await user.keyboard("{Enter}");
  expect(garage).toHaveAttribute("aria-pressed", "true");
  const selected = within(screen.getByRole("region", { name: "Selected travel option" }));
  expect(selected.getByText("Paid parking · amount not listed")).toBeVisible();
  await user.click(toggle);
  await accessibilityPanel.findByText("Parking", { exact: true });
  expect(screen.queryByRole("region", { name: "Selected travel option" })).toBeNull();
});

it("keeps the menu evidence paired with a positive price", async () => {
  const sample = { item: "Sandwich", reference_url: "https://example.org/menu", verified_at: "2026-12-14" };
  const priced = { ...place, price: 8.50, menu_sample: sample };
  const request = (row: Payload) => new HttpPlacesApiClient("/api", async () =>
    Response.json({ ...search, places: [row] })).searchPlaces();
  await expect(request(priced)).resolves.toMatchObject({ places: [priced] });
  await expect(request({ ...place, menu_sample: null })).resolves.toBeDefined();
  for (const bad of [
    { ...priced, price: null },
    { ...priced, menu_sample: { ...sample, item: false } },
    { ...priced, menu_sample: { ...sample, reference_url: "javascript:alert(1)" } },
    { ...priced, menu_sample: { item: "Sandwich" } },
  ]) {
    await expect(request(bad)).rejects.toMatchObject({ payload: { code: "INVALID_RESPONSE" } });
  }
});

it("sends a live menu item cap with cents using the private search body", async () => {
  const user = userEvent.setup();
  const requests = renderHttpApp();
  await user.click(screen.getByText(/More filters/));
  await user.type(screen.getByLabelText("Max menu item price ($)"), "8.50");
  await user.click(screen.getByRole("button", { name: "Search" }));
  expect(await screen.findByText(/Only places with a dated menu example/)).toBeVisible();
  await vi.waitFor(() => expect(requests.mock.calls.some(([, init]) =>
    init?.method === "POST" && JSON.parse(String(init.body)).max_price === 8.5
  )).toBe(true));
});

it("displays the exact item price, date and menu source on the selected branch", async () => {
  const user = userEvent.setup();
  const sample = { item: "Sandwich", reference_url: "https://example.org/menu", verified_at: "2026-12-14" };
  renderHttpApp({ ...detail, place: { ...place, price: 8.5, menu_sample: sample } });
  await user.click(await screen.findByText(place.name));
  expect(await screen.findByText("Sandwich · $8.50")).toBeVisible();
  expect(screen.getByText(/Checked 2026-12-14/)).toBeVisible();
  expect(screen.getByRole("link", { name: "Menu" })).toHaveAttribute("href", sample.reference_url);
});
