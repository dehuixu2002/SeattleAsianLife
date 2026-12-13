import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import App from "../src/App";
import { MockPlacesApiClient } from "../src/api";

describe("Cycle 3 frontend bugfix regressions", () => {
  it("shows car parking beyond the first 3 nearby facilities and renders inspection events", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Show filters" }));

    await user.click(await screen.findByTitle("SYNTHETIC: U-District Noodle House"));

    await waitFor(() => {
      expect(screen.getByText(/Transit: 2 · Bike: 1 · Parking: 1/)).toBeInTheDocument();
    });

    // Previously hidden by .slice(0, 3) because transit (2) + bike (1) took all 3 slots.
    expect(
      screen.getByRole("button", { name: /SYNTHETIC: U-District Public Lot A/i }),
    ).toBeInTheDocument();

    // Inspection event details are rendered instead of just the count.
    expect(screen.getByText(/2026-08-14/)).toBeInTheDocument();
    expect(screen.getByText(/Violations: 2/)).toBeInTheDocument();
  });

  it("keeps Search enabled when only accessibility radius is invalid and matches dim sum in mock mode", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Show filters" }));

    await waitFor(() => expect(screen.getByTitle("SYNTHETIC: U-District Noodle House")).toBeInTheDocument());

    await user.click(screen.getByTitle("SYNTHETIC: U-District Noodle House"));
    const radiusInput = screen.getByLabelText("Distance from place (m)");
    fireEvent.change(radiusInput, { target: { value: "6000" } });
    expect(screen.getByText(/Enter a radius from 0 to 5000 m\./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Search" })).toBeEnabled();

    await user.type(screen.getByLabelText("Cuisine"), "dim sum");
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByTitle("SYNTHETIC: Harbor Dim Sum")).toBeInTheDocument();
    });
  });
});
