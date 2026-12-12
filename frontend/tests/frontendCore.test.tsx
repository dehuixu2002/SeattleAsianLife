import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { App } from "../src/App";
import { MockPlacesApiClient } from "../src/api";
import { DISTANCE_CAVEAT } from "../src/types";

describe("Workstream H frontend-core search and selection coordination", () => {
  it("supports UW campus origin presets, search radius, and meter/km/mi display", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Show filters" }));

    await screen.findByText(/SYNTHETIC: U-District Noodle House/);

    const originSelect = screen.getByLabelText("Starting origin");
    const radiusInput = screen.getByLabelText("Search radius (m)");
    expect(radiusInput).toBeDisabled();

    await user.selectOptions(originSelect, "uw-red-square");
    expect(radiusInput).toBeEnabled();
    await user.type(radiusInput, "1000");
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByText(DISTANCE_CAVEAT)).toBeInTheDocument();
    });
    expect(screen.getAllByText(/\d+ m \(\d+\.\d{2} km · \d+\.\d{2} mi\)/).length).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: "Reset" }));
    expect(originSelect).toHaveValue("");
    expect(radiusInput).toBeDisabled();
    expect(radiusInput).toHaveValue("");
  });

  it("blocks submit on invalid search radius and clears selection when search excludes place", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Show filters" }));

    const noodleButton = await screen.findByRole("button", {
      name: /SYNTHETIC: U-District Noodle House/,
    });
    await user.click(noodleButton);

    await waitFor(() => {
      expect(screen.getByLabelText("Interactive map")).toHaveAttribute(
        "data-selected-place", "sal_osm_node_900001",
      );
    });

    await user.selectOptions(screen.getByLabelText("Starting origin"), "uw-red-square");
    const searchRadius = screen.getByLabelText("Search radius (m)");
    await user.type(searchRadius, "60000");
    expect(screen.getByText(/Enter a search radius from 0 to 50000 m\./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Search" })).toBeDisabled();

    await user.clear(searchRadius);
    await user.selectOptions(screen.getByLabelText("Starting origin"), "");
    await user.type(screen.getByLabelText("Search keyword"), "Northgate");
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByLabelText("Interactive map")).toHaveAttribute("data-selected-place", "");
    });
  });
});
