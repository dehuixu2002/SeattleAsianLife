import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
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
