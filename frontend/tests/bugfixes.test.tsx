import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { MockPlacesApiClient } from "../src/api";

describe("Cycle 3 frontend bugfix regressions", () => {
  it("shows car parking beyond the first 3 nearby facilities and renders inspection events", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);

    await user.click(await screen.findByText("SYNTHETIC: U-District Noodle House"));

    await user.click(screen.getByText("Transit, biking and parking", { exact: true }));
    const nearby = within(screen.getByRole("region", { name: "Nearby facilities" }));
    await user.click(await nearby.findByText("Parking", { exact: true }));

    // Previously hidden by .slice(0, 3) because transit (2) + bike (1) took all 3 slots.
    expect(
      nearby.getByRole("button", { name: /SYNTHETIC: U-District Public Lot A/i }),
    ).toBeInTheDocument();

    // Inspection event details are rendered instead of just the count.
    await user.click(screen.getByText("Food inspections", { exact: true }));
    expect(screen.getByText(/2026-08-14/)).toBeInTheDocument();
    expect(screen.getByText(/Violations: 2/)).toBeInTheDocument();
  });

  it("keeps Search enabled when only accessibility radius is invalid and matches dim sum in mock mode", async () => {
    const user = userEvent.setup();
    render(<App apiClient={new MockPlacesApiClient()} />);

    await waitFor(() => expect(screen.getByText("Places (9)")).toBeInTheDocument());

    await user.click(screen.getByText("More filters", { exact: true }));
    const radiusInput = screen.getByLabelText("Look for stops and parking within (m)");
    fireEvent.change(radiusInput, { target: { value: "6000" } });
    expect(screen.getByText(/Enter a radius from 0 to 5000 m\./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Search" })).toBeEnabled();

    await user.type(screen.getByLabelText("Cuisine"), "dim sum");
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => {
      expect(screen.getByText("SYNTHETIC: Harbor Dim Sum")).toBeInTheDocument();
    });
  });

  it("links directions for an address-only place and withholds uncertain inspection events", async () => {
    const user = userEvent.setup();
    const client = new MockPlacesApiClient();
    const getDetail = client.getPlaceDetail.bind(client);
    const getHistory = client.getPlaceInspections.bind(client);
    vi.spyOn(client, "getPlaceDetail").mockImplementation(async (id) => {
      const detail = await getDetail(id);
      return {
        ...detail, directions_url: null,
        place: { ...detail.place, latitude: null, longitude: null },
      };
    });
    vi.spyOn(client, "getPlaceInspections").mockImplementation(async (id) => {
      const history = await getHistory(id);
      expect(history.inspections.length).toBeGreaterThan(0);
      return { ...history, status: "uncertain", match_status: "uncertain" };
    });
    render(<App apiClient={client} />);

    await user.click(await screen.findByText("SYNTHETIC: U-District Noodle House"));
    const detail = within(screen.getByRole("region", { name: "Place detail" }));
    const directions = await detail.findByRole("link", { name: "Get directions" });
    expect(new URL((directions as HTMLAnchorElement).href).searchParams.get("destination"))
      .toContain("University Way");
    await user.click(screen.getByText("Food inspections", { exact: true }));
    const history = within(screen.getByRole("region", { name: "Inspection history" }));
    expect(await history.findByText(/couldn’t verify that the available inspection records belong to this place/)).toBeInTheDocument();
    expect(history.queryByText(/2026-08-14/)).toBeNull();
  });
});
