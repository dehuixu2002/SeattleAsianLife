import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import App from "../src/App";
import { MockPlacesApiClient } from "../src/api";

it("saves a minimal place reference and clears it from this browser", async () => {
  const user = userEvent.setup();
  const storage = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => storage.get(key) ?? null,
    setItem: (key: string, text: string) => storage.set(key, text),
    removeItem: (key: string) => storage.delete(key),
  });
  try {
    const client = new MockPlacesApiClient();
    const first = render(<App apiClient={client} />);
    await user.click(await screen.findByText("SYNTHETIC: U-District Noodle House"));
    const detail = within(screen.getByLabelText("Place detail"));
    await user.click(await detail.findByRole("button", { name: /Save/ }));
    expect(detail.getByRole("link", { name: /Apple Maps/ })).toHaveAttribute(
      "href", expect.stringContaining("https://maps.apple.com/"),
    );
    expect(detail.getByRole("link", { name: /Google Maps/ })).toHaveAttribute(
      "href", expect.stringContaining("https://www.google.com/maps/dir/"),
    );
    await user.click(detail.getByText("Copy address"));
    expect(await detail.findByText("Address copied")).toBeVisible();
    const saved = JSON.parse(storage.get("sal_demo_favorites_v1")!);
    expect(Object.keys(saved[0]).sort()).toEqual(["category", "name", "place_id"]);
    first.unmount();
    render(<App apiClient={client} />);
    await user.click(await screen.findByText("Saved (1) · Recent (0)"));
    await user.click(screen.getByText("Clear saved and recent places"));
    expect(storage.size).toBe(0);
  } finally {
    vi.unstubAllGlobals();
  }
});

it("sorts only the displayed results by name", async () => {
  const user = userEvent.setup();
  render(<App apiClient={new MockPlacesApiClient()} />);
  await user.selectOptions(await screen.findByLabelText("Sort results"), "name_asc");
  const list = screen.getByLabelText("Search results");
  const names = Array.from(list.querySelectorAll(".sal-place-name"), el => el.textContent!);
  expect(names.length).toBeGreaterThan(1);
  expect(names).toEqual([...names].sort((a, b) => a.localeCompare(b)));
});

it("allows removing a saved place when its detail lookup fails", async () => {
  const user = userEvent.setup();
  const storage = new Map<string, string>();
  storage.set("sal_demo_favorites_v1", JSON.stringify([
    { place_id: "stale_place_id", name: "Closed Spot", category: "restaurant" },
  ]));
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => storage.get(key) ?? null,
    setItem: (key: string, text: string) => storage.set(key, text),
    removeItem: (key: string) => storage.delete(key),
  });
  try {
    const client = new MockPlacesApiClient();
    render(<App apiClient={client} />);
    await user.click(await screen.findByText("Saved (1) · Recent (0)"));
    await user.click(screen.getByRole("button", { name: "Closed Spot" }));
    const detail = within(screen.getByLabelText("Place detail"));
    await user.click(await detail.findByRole("button", { name: "Remove from saved" }));
    expect(storage.size).toBe(0);
  } finally {
    vi.unstubAllGlobals();
  }
});

it("keeps a map tile opt-out across remounts", async () => {
  const user = userEvent.setup();
  const storage = new Map<string, string>();
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => storage.get(key) ?? null,
    setItem: (key: string, text: string) => storage.set(key, text),
    removeItem: (key: string) => storage.delete(key),
  });
  try {
    const first = render(<App apiClient={new MockPlacesApiClient()} />);
    await user.click(screen.getByLabelText(/Load OpenStreetMap tiles/));
    first.unmount();
    render(<App apiClient={new MockPlacesApiClient()} />);
    expect(screen.getByLabelText(/Load OpenStreetMap tiles/)).not.toBeChecked();
  } finally {
    vi.unstubAllGlobals();
  }
});
