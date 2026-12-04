import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { MockPlacesApiClient, SIMULATED_ERROR_QUERY } from "../src/api";
import { DISTANCE_CAVEAT, INSPECTION_DISCLAIMER } from "../src/types";

describe("App shell integration", () => {
  it("renders mock banner, search bar, nullable place records, and Johnson placeholders offline", async () => {
    render(<App apiClient={new MockPlacesApiClient()} />);

    expect(
      screen.getByText(/Synthetic Mock Mode \(VITE_USE_MOCK_API=true\)/i),
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("Places (9)")).toBeInTheDocument();
    });

    // Nullable fields render gracefully without crashes.
    expect(
      screen.getByText("SYNTHETIC: Emerald Tea Pavilion"),
    ).toBeInTheDocument();
    expect(screen.getByText(/No cuisine tag/i)).toBeInTheDocument();
    expect(screen.getByText(/Missing coordinates/i)).toBeInTheDocument();

    // Unverified SDOT/OSM parking overlay must default to hidden (false).
    const unverifiedToggle = screen.getByLabelText(
      /Unverified SDOT\/OSM \(Verify signage\)/i,
    ) as HTMLInputElement;
    expect(unverifiedToggle.checked).toBe(false);
  });

  it("filters multi-valued cuisine tokens, propagates selection, and displays caveats + partial availability", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);

    await waitFor(() => {
      expect(screen.getByText("Places (9)")).toBeInTheDocument();
    });

    const cuisineInput = screen.getByLabelText("Cuisine token");
    await user.type(cuisineInput, "noodles");
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByText("Places (2)")).toBeInTheDocument();
    });

    await user.click(screen.getByText("SYNTHETIC: King Noodle House"));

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
    expect(
      screen.getByRole("button", {
        name: /Clear Selected Facility \(fac_sea_gar_105\)/i,
      }),
    ).toBeInTheDocument();

    // Toggle unverified parking layer cleanly across shared state.
    await user.click(
      screen.getByRole("button", { name: "Toggle Unverified Parking" }),
    );
    const unverifiedCheckbox = screen.getByLabelText(
      /Unverified SDOT\/OSM \(Verify signage\)/i,
    ) as HTMLInputElement;
    expect(unverifiedCheckbox.checked).toBe(true);
  });

  it("renders accessible error alert when backend search fails", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);

    await waitFor(() => {
      expect(screen.getByText("Places (9)")).toBeInTheDocument();
    });

    await user.type(
      screen.getByLabelText("Search keyword"),
      SIMULATED_ERROR_QUERY,
    );
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(
        /SEARCH_BACKEND_ERROR/i,
      );
    });
  });
});

it("reconciles hidden facilities and clears selection on a successful empty search", async () => {
  const user = userEvent.setup();
  render(<App apiClient={new MockPlacesApiClient()} />);
  await user.click(await screen.findByText("SYNTHETIC: King Noodle House"));
  const unverified = screen.getByLabelText(/Unverified SDOT\/OSM \(Verify signage\)/i);
  expect(screen.queryByRole("button", { name: /S Weller Unclassified Parcel/ })).toBeNull();
  await user.click(unverified);
  const candidate = await screen.findByRole("button", { name: /S Weller Unclassified Parcel.*Unverified/ });
  await user.click(candidate);
  expect(candidate).toHaveAttribute("aria-pressed", "true");
  await user.click(unverified);
  expect(screen.queryByRole("button", { name: /S Weller Unclassified Parcel|Clear Selected Facility/ })).toBeNull();
  await user.type(screen.getByLabelText("Search keyword"), "nonexistent destination");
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
  await waitFor(() => expect(screen.getByText(/Transit: 2/)).toBeInTheDocument());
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

  const radiusInput = screen.getByLabelText("Accessibility radius (m)") as HTMLInputElement;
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
  await waitFor(() => expect(screen.getByText("Select a place to inspect details.")).toBeInTheDocument());
  expect(radiusInput.value).toBe("");
  expect(priceInput.value).toBe("");
});
