import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { MockPlacesApiClient, SIMULATED_ERROR_QUERY } from "../src/api";
import { SYNTHETIC_PLACES } from "../src/mocks/data";
import { DISTANCE_CAVEAT, DISTANCE_UNIT, INSPECTION_DISCLAIMER } from "../src/types";

describe("App shell integration", () => {
  it("selects a place on page two and restarts pagination for a new search", async () => {
    const user = userEvent.setup();
    const client = new MockPlacesApiClient();
    const place = SYNTHETIC_PLACES[0]!;
    const records = Array.from({ length: 200 }, (_, index) => ({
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
    await userEvent.setup().click(screen.getByRole("button", { name: "Show filters" }));

    await screen.findByTitle("Test place 0");
    const keyword = screen.getByLabelText("Search keyword");
    await user.type(keyword, "Noodle");
    await user.click(screen.getByRole("button", { name: "Next places" }));
    expect(search.mock.lastCall?.[0]).toMatchObject({ offset: 200, limit: 200, keyword: "" });
    const secondPagePlace = await screen.findByRole("button", { name: /U-District Noodle House/ });
    await user.click(secondPagePlace);
    expect(await screen.findByRole("heading", {name: place.name})).toBeInTheDocument();
    expect(details).toHaveBeenCalledWith(place.place_id, expect.anything());
    expect(screen.getByRole("button", { name: "Next places" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Previous places" }));
    expect(search.mock.lastCall?.[0]).toMatchObject({ offset: 0, limit: 200, keyword: "" });
    await screen.findByRole("button", { name: /^Test place 0$/ });
    await user.click(screen.getByRole("button", { name: "Next places" }));
    await screen.findByRole("button", { name: /U-District Noodle House/ });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(search.mock.lastCall?.[0]).toMatchObject({ offset: 0, limit: 200, keyword: "Noodle" });
    await screen.findByText("1 places on this map page");
  });

  it("renders mock banner, search bar, nullable place records, and data panels offline", async () => {
    render(<App apiClient={new MockPlacesApiClient()} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Show filters" }));

    expect(screen.getByText("Demo data (synthetic)")).toBeInTheDocument();
    await screen.findByTitle("SYNTHETIC: U-District Noodle House");
    expect(screen.queryByLabelText("Max price ($)")).toBeNull();
    expect(screen.queryByLabelText(/Unverified SDOT/)).toBeNull();
  });

  it("filters multi-valued cuisine tokens, propagates selection, and displays caveats + partial availability", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Show filters" }));

    await waitFor(() => {
      expect(screen.getByTitle("SYNTHETIC: U-District Noodle House")).toBeInTheDocument();
    });

    const cuisineInput = screen.getByLabelText("Cuisine");
    await user.type(cuisineInput, "noodles");
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByText("2 places on this map page")).toBeInTheDocument();
    });

    await user.click(screen.getByTitle("SYNTHETIC: King Noodle House"));

    await waitFor(() => {
      expect(
        screen.getByText(
          /Unavailable categories: bicycle_parking \(not_loaded\)/i,
        ),
      ).toBeInTheDocument();
    });

    expect(screen.getByText(INSPECTION_DISCLAIMER)).toBeInTheDocument();
    expect(screen.getByText(DISTANCE_CAVEAT)).toBeInTheDocument();

    // Facility selection callback propagates from Accessibility placeholder to Map & Parking placeholders.
    await user.click(
      screen.getByRole("button", {
        name: /SYNTHETIC: Chinatown Gate Garage \(224m\)/i,
      }),
    );
    expect(screen.getByRole("button", { name: /Chinatown Gate Garage.*224m/i })).toHaveAttribute("aria-pressed", "true");
  });

  it("renders accessible error alert when backend search fails", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Show filters" }));

    await waitFor(() => {
      expect(screen.getByTitle("SYNTHETIC: U-District Noodle House")).toBeInTheDocument();
    });

    await user.type(
      screen.getByLabelText("Search keyword"),
      SIMULATED_ERROR_QUERY,
    );
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        /Simulated API error/i,
      );
    });
  });
});

it("reconciles hidden facilities and clears selection on a successful empty search", async () => {
  const user = userEvent.setup();
  render(<App apiClient={new MockPlacesApiClient()} />);
  await userEvent.setup().click(screen.getByRole("button", { name: "Show filters" }));
  await user.click(await screen.findByTitle("SYNTHETIC: King Noodle House"));
  const garage = await screen.findByRole("button", { name: /Chinatown Gate Garage.*224m/i });
  await user.click(garage);
  expect(garage).toHaveAttribute("aria-pressed", "true");
  await user.click(screen.getByLabelText(/Customer \/ Permit Parking/i));
  expect(screen.queryByRole("button", { name: /Chinatown Gate Garage.*224m/i })).toBeNull();
  await user.type(screen.getByLabelText("Search keyword"), "nonexistent destination");
  await user.click(screen.getByRole("button", { name: "Search" }));
  await screen.findByText("No places matched your filters.");
  expect(screen.getByText("Choose a place on the map to see its details.")).toBeInTheDocument();
});

it("rejects invalid facility radii without sending requests or wiping valid accessibility data", async () => {
  const client = new MockPlacesApiClient();
  const accessSpy = vi.spyOn(client, "getPlaceAccessibility");
  render(<App apiClient={client} />);
  await userEvent.setup().click(screen.getByRole("button", { name: "Show filters" }));

  await waitFor(() => expect(screen.getByTitle("SYNTHETIC: U-District Noodle House")).toBeInTheDocument());
  fireEvent.click(screen.getByTitle("SYNTHETIC: U-District Noodle House"));
  await waitFor(() => expect(screen.getByText(/Transit: 2/)).toBeInTheDocument());
  const callsAfterSelect = accessSpy.mock.calls.length;

  const radiusInput = screen.getByLabelText("Distance from place (m)") as HTMLInputElement;
  for (const badRadius of ["6000", "-1", "Infinity", "NaN"]) {
    fireEvent.change(radiusInput, { target: { value: badRadius } });
    expect(screen.getByText(/Enter a radius from 0 to 5000 m\./)).toBeInTheDocument();
  }
  // Previously loaded valid accessibility remains visible and no invalid request fired.
  expect(screen.getByText(/Transit: 2/)).toBeInTheDocument();
  await act(async () => {
    await new Promise((r) => setTimeout(r, 300));
  });
  expect(accessSpy.mock.calls.length).toBe(callsAfterSelect);

  // Valid debounced radius triggers an accessibility update once debounce settles.
  fireEvent.change(radiusInput, { target: { value: "0" } });
  await waitFor(() => expect(screen.getByText(/Radius: 0 meters/)).toBeInTheDocument());

  fireEvent.click(screen.getByRole("button", { name: "Reset" }));
  await waitFor(() => expect(screen.getByText("Choose a place on the map to see its details.")).toBeInTheDocument());
  expect(screen.queryByLabelText("Distance from place (m)")).toBeNull();

});
