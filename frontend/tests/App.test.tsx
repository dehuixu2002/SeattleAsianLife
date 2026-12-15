import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { MockPlacesApiClient, SIMULATED_ERROR_QUERY } from "../src/api";
import { SYNTHETIC_PLACES } from "../src/mocks/data";
import { DISTANCE_UNIT, INSPECTION_DISCLAIMER } from "../src/types";

describe("App shell integration", () => {
  it("selects a place on page two and restarts pagination for a new search", async () => {
    const user = userEvent.setup();
    const client = new MockPlacesApiClient();
    const place = SYNTHETIC_PLACES[0]!;
    const records = Array.from({ length: 50 }, (_, index) => ({
      ...place, place_id: `test-place-${index}`, name: `Test place ${index}`,
    })).concat(place);
    const search = vi.spyOn(client, "searchPlaces").mockImplementation(async (params = {}) => {
      const { keyword, limit = 50, offset = 0 } = params;
      const matches = keyword ? [place] : records;
      const places = matches.slice(offset, offset + limit);
      return {
        status: places.length ? "results" : "empty", places,
        total_count: matches.length, returned_count: places.length, limit, offset,
        distance_unit: DISTANCE_UNIT,
      };
    });
    const details = vi.spyOn(client, "getPlaceDetail");
    render(<App apiClient={client} />);

    await screen.findByText("Places (51)");
    const keyword = screen.getByLabelText("Search places");
    await user.type(keyword, "Noodle");
    await user.click(screen.getByRole("button", { name: "Next page" }));
    expect(search.mock.lastCall?.[0]).toMatchObject({ offset: 50, limit: 50, keyword: "" });
    const list = within(screen.getByRole("region", { name: "Search results" }));
    const secondPagePlace = await list.findByRole("button", { name: /U-District Noodle House/ });
    await user.click(secondPagePlace);
    expect(secondPagePlace).toHaveAttribute("aria-pressed", "true");
    expect(details).toHaveBeenCalledWith(place.place_id, expect.anything());
    expect(screen.getByRole("button", { name: "Next page" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Previous page" }));
    expect(search.mock.lastCall?.[0]).toMatchObject({ offset: 0, limit: 50, keyword: "" });
    await list.findByRole("button", { name: /Test place 0 / });
    expect(screen.getByLabelText("Seattle discovery map")).toHaveTextContent(`Selected ${place.name}`);
    await user.click(screen.getByRole("button", { name: "Next page" }));
    await list.findByRole("button", { name: /U-District Noodle House/ });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(search.mock.lastCall?.[0]).toMatchObject({ offset: 0, limit: 50, keyword: "Noodle" });
    await screen.findByText("Places (1)");
  });

  it("renders mock banner, search bar and nullable place records offline", async () => {
    render(<App apiClient={new MockPlacesApiClient()} />);

    expect(
      screen.getByText("Sample data for demonstration only."),
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("Places (9)")).toBeInTheDocument();
    });

    // Nullable fields render gracefully without crashes.
    expect(
      screen.getByText("SYNTHETIC: Emerald Tea Pavilion"),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("Parking that needs verification")).toBeNull();
    expect(screen.queryByText(/READY \(\d+\/\d+ loaded\)|Inactive\/error datasets/)).toBeNull();
  });

  it("filters multi-valued cuisine tokens, propagates selection, and displays caveats + partial availability", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);

    await waitFor(() => {
      expect(screen.getByText("Places (9)")).toBeInTheDocument();
    });

    await user.click(screen.getByText("More filters", { exact: true }));
    const cuisineInput = screen.getByLabelText("Cuisine");
    await user.type(cuisineInput, "noodles");
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByText("Places (2)")).toBeInTheDocument();
    });

    await user.click(screen.getByText("SYNTHETIC: King Noodle House"));

    await user.click(screen.getByText("Food inspections", { exact: true }));
    await user.click(screen.getByText("Transit, biking and parking", { exact: true }));
    await waitFor(() => {
      const bikes = screen.getByText("Bike racks", { exact: true });
      expect(
        bikes.closest("details"),
      ).toBeInTheDocument();
    });
    await user.click(screen.getByText("Bike racks", { exact: true }));
    expect(screen.getByText("Bike racks information is currently unavailable.")).toBeInTheDocument();

    expect(screen.getByText(INSPECTION_DISCLAIMER)).toBeInTheDocument();
    expect(screen.getByText(/Distances are straight-line estimates/)).toBeInTheDocument();

    const nearby = within(screen.getByRole("region", { name: "Nearby facilities" }));
    await user.click(nearby.getByText("Parking", { exact: true }));
    await user.click(nearby.getByRole("button", { name: /SYNTHETIC: Chinatown Gate Garage/ }));
    expect(screen.getByRole("region", { name: "Selected travel option" }))
      .toHaveTextContent("Chinatown Gate Garage");

    await user.click(screen.getByText("Map options", { exact: true }));
    const unverifiedCheckbox = screen.getByLabelText("Parking that needs verification");
    expect(unverifiedCheckbox).not.toBeChecked();
    await user.click(unverifiedCheckbox);
    expect(unverifiedCheckbox).toBeChecked();
  });

  it("renders accessible error alert when backend search fails", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);

    await waitFor(() => {
      expect(screen.getByText("Places (9)")).toBeInTheDocument();
    });

    await user.type(
      screen.getByLabelText("Search places"),
      SIMULATED_ERROR_QUERY,
    );
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        "Search is temporarily unavailable.",
      );
    });
  });
});

it("reconciles hidden facilities and clears selection on a successful empty search", async () => {
  const user = userEvent.setup();
  render(<App apiClient={new MockPlacesApiClient()} />);
  await user.click(await screen.findByText("SYNTHETIC: King Noodle House"));
  const map = within(screen.getByRole("region", { name: "Seattle discovery map" }));
  await user.click(map.getByRole("button", { name: "Getting there" }));
  await user.click(map.getByText("Map options", { exact: true }));
  const unverified = map.getByLabelText("Parking that needs verification");
  expect(map.queryByRole("button", { name: /S Weller Unclassified Parcel/ })).toBeNull();
  await user.click(unverified);
  const nearby = within(screen.getByRole("region", { name: "Nearby facilities" }));
  const candidate = await map.findByRole("button", { name: /S Weller Unclassified Parcel/ });
  candidate.focus();
  await user.keyboard("{Enter}");
  expect(nearby.getByRole("button", { name: /S Weller Unclassified Parcel/ }))
    .toHaveAttribute("aria-pressed", "true");
  await user.click(unverified);
  expect(map.queryByRole("button", { name: /S Weller Unclassified Parcel/ })).toBeNull();
  await user.type(screen.getByLabelText("Search places"), "nonexistent destination");
  await user.click(screen.getByRole("button", { name: "Search" }));
  await screen.findByText("Places (0)");
  expect(screen.getByText("Select a place to inspect details.")).toBeInTheDocument();
});

it("rejects invalid max_price and radius_m without sending requests or wiping valid accessibility data", async () => {
  const client = new MockPlacesApiClient();
  const searchSpy = vi.spyOn(client, "searchPlaces");
  const accessSpy = vi.spyOn(client, "getPlaceAccessibility");
  render(<App apiClient={client} />);

  await waitFor(() => expect(screen.getByText("Places (9)")).toBeInTheDocument());
  fireEvent.click(screen.getByText("SYNTHETIC: U-District Noodle House"));
  await screen.findByText(/Within 500 m/);
  const callsAfterSelect = accessSpy.mock.calls.length;

  const priceInput = screen.getByLabelText("Max price ($)") as HTMLInputElement;
  const searchBtn = screen.getByRole("button", { name: "Search" }) as HTMLButtonElement;
  for (const badPrice of ["-5", "Infinity", "NaN", "abc"]) {
    fireEvent.change(priceInput, { target: { value: badPrice } });
    expect(screen.getByText(/Enter a non-negative price\./)).toBeInTheDocument();
    expect(searchBtn.disabled).toBe(true);
  }
  const searchCallsBeforeBadSubmit = searchSpy.mock.calls.length;
  fireEvent.submit(screen.getByRole("form", { name: "Place search filters" }));
  expect(searchSpy.mock.calls.length).toBe(searchCallsBeforeBadSubmit);

  fireEvent.change(priceInput, { target: { value: "" } });
  expect(searchBtn.disabled).toBe(false);

  const radiusInput = screen.getByLabelText("Look for stops and parking within (m)") as HTMLInputElement;
  for (const badRadius of ["6000", "-1", "Infinity", "NaN"]) {
    fireEvent.change(radiusInput, { target: { value: badRadius } });
    expect(screen.getByText(/Enter a radius from 0 to 5000 m\./)).toBeInTheDocument();
  }
  // Previously loaded valid accessibility remains visible and no invalid request fired.
  expect(screen.getByText(/Within 500 m/)).toBeInTheDocument();
  await act(async () => {
    await new Promise((r) => setTimeout(r, 300));
  });
  expect(accessSpy.mock.calls.length).toBe(callsAfterSelect);

  // Valid debounced radius triggers an accessibility update once debounce settles.
  fireEvent.change(radiusInput, { target: { value: "0" } });
  await waitFor(() => expect(screen.getByText(/Within 0 m/)).toBeInTheDocument());

  fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
  await waitFor(() => expect(screen.getByText("Select a place to inspect details.")).toBeInTheDocument());
  expect(radiusInput.value).toBe("");
  expect(priceInput.value).toBe("");
});

it("offers manual selection when browser location is denied", async () => {
  const user = userEvent.setup();
  const locate = vi.fn((_success, fail) => fail({ code: 1 }));
  const original = Object.getOwnPropertyDescriptor(navigator, "geolocation");
  Object.defineProperty(navigator, "geolocation", {
    configurable: true, value: { getCurrentPosition: locate },
  });
  try {
    render(<App />);
    expect(locate).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: /Use my location/ }));
    expect(await screen.findByText(/Location unavailable/)).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Set starting point" }));
    expect(screen.getByText(/Click the map/)).toBeVisible();
    expect(locate).toHaveBeenCalledTimes(1);
  } finally {
    if (original) Object.defineProperty(navigator, "geolocation", original);
    else Reflect.deleteProperty(navigator, "geolocation");
  }
});

it("opens local sample results directly and ignores unknown questions", async () => {
  const user = userEvent.setup();
  const client = new MockPlacesApiClient();
  const search = vi.spyOn(client, "searchPlaces");
  render(<App apiClient={client} />);
  await screen.findByText("Places (9)");
  search.mockClear();
  await user.click(screen.getByRole("button", { name: /AI search/ }));
  await user.type(screen.getByLabelText("Ask about Seattle"), "Anything open?{Enter}");
  expect(screen.getByText(/Only the sample/)).toBeVisible();
  expect(search).not.toHaveBeenCalled();
  await user.click(screen.getByText("Show me dim sum in Seattle"));
  expect(screen.queryByText(/Replace search filters/)).toBeNull();
  expect(search.mock.calls[0]?.[0]).toMatchObject({ cuisine: "dim_sum", offset: 0 });
  expect(await screen.findByText("Places (1)")).toBeVisible();
});

it("clears AI-applied filters when the user submits a normal keyword search", async () => {
  const user = userEvent.setup();
  const client = new MockPlacesApiClient();
  const search = vi.spyOn(client, "searchPlaces");
  render(<App apiClient={client} />);
  await screen.findByText("Places (9)");

  await user.click(screen.getByRole("button", { name: /AI search/ }));
  await user.type(
    screen.getByLabelText("Ask about Seattle"),
    "Vietnamese food between U District and UW Red Square{Enter}",
  );
  await screen.findByText("U District Station + UW Red Square");
  expect(screen.getByText("Matched locally")).toBeVisible();

  search.mockClear();
  fireEvent.change(screen.getByLabelText("Search places"), { target: { value: "noodle" } });
  await user.click(screen.getByRole("button", { name: "Search" }));

  expect(search).toHaveBeenCalledTimes(1);
  expect(search.mock.calls[0]?.[0]).toMatchObject({
    keyword: "noodle",
    category: "",
    cuisine: "",
    origin_lat: null,
    origin_lon: null,
    max_distance_m: null,
    required_facility: null,
    offset: 0,
  });
  expect(screen.queryByText("Matched locally")).toBeNull();
  expect(screen.queryByText("U District Station + UW Red Square")).toBeNull();
});

it.each([true, false])("uses the current radius at submit, facility first = %s", async (facilityFirst) => {
  const client = new MockPlacesApiClient();
  const search = vi.spyOn(client, "searchPlaces");
  render(<App apiClient={client} />);
  await screen.findByText("Places (9)");
  const select = () => fireEvent.change(screen.getByLabelText("Require nearby verified facility"), {
    target: { value: "verified_parking" },
  });
  if (facilityFirst) select();
  fireEvent.change(screen.getByLabelText("Look for stops and parking within (m)"), {
    target: { value: "50" },
  });
  if (!facilityFirst) select();
  else await act(async () => { await new Promise(resolve => setTimeout(resolve, 300)); });
  fireEvent.submit(screen.getByRole("form", { name: "Place search filters" }));
  await waitFor(() => expect(search.mock.calls.at(-1)?.[0]).toMatchObject({
    required_facility: "verified_parking", facility_radius_m: 50, include_restricted_parking: false,
  }));
});
