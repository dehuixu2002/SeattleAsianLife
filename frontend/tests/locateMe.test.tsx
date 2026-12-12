import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { MockPlacesApiClient } from "../src/api";
import { UW_ORIGIN_PRESETS } from "../src/components/search/SearchFilterBar";
import { GEOLOCATION_TIMEOUT_MS } from "../src/hooks/useGeolocationOrigin";
import {
  DEFAULT_PARKING_LAYER_VISIBILITY,
  getVisibleFacilities,
} from "../src/types";

const originalGeolocation = Object.getOwnPropertyDescriptor(
  navigator,
  "geolocation",
);
const originalUserAgent = Object.getOwnPropertyDescriptor(
  navigator,
  "userAgent",
);

function mockGeolocation(
  impl: Partial<Geolocation> | undefined,
): void {
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: impl,
  });
}

afterEach(() => {
  if (originalGeolocation) {
    Object.defineProperty(navigator, "geolocation", originalGeolocation);
  } else {
    Reflect.deleteProperty(navigator, "geolocation");
  }
  if (originalUserAgent) {
    Object.defineProperty(navigator, "userAgent", originalUserAgent);
  }
  vi.restoreAllMocks();
});

describe("Locate me browser geolocation", () => {
  it("requests geolocation once only on click with timeout, updates custom origin and search results, and syncs back to UW campus", async () => {
    const user = userEvent.setup();
    const client = new MockPlacesApiClient();
    const searchSpy = vi.spyOn(client, "searchPlaces");

    let pendingSuccess: PositionCallback | null = null;
    const getCurrentPosition = vi.fn<Geolocation["getCurrentPosition"]>(
      (onSuccess) => {
        pendingSuccess = onSuccess;
      },
    );
    mockGeolocation({ getCurrentPosition });

    render(<App apiClient={client} />);
    await screen.findByText("Places (9)");

    // Never calls geolocation automatically on mount.
    expect(getCurrentPosition).not.toHaveBeenCalled();

    // Pre-apply a cuisine filter to ensure Locate me preserves current filters.
    await user.type(screen.getByLabelText("Cuisine token"), "noodles");
    await user.click(screen.getByRole("button", { name: "Search" }));
    await screen.findByText("Places (2)");

    const locateBtn = screen.getByRole("button", { name: "Locate me" });
    await user.click(locateBtn);

    expect(getCurrentPosition).toHaveBeenCalledTimes(1);
    expect(getCurrentPosition.mock.calls[0]?.[2]).toMatchObject({
      timeout: GEOLOCATION_TIMEOUT_MS,
    });
    expect(screen.getByRole("button", { name: "Locating..." })).toBeDisabled();
    expect(screen.getByText(/Locating your position/i)).toBeInTheDocument();

    // Resolve with simulated Capitol Hill / South Lake Union coordinates.
    await act(async () => {
      pendingSuccess?.({
        coords: {
          latitude: 47.6205,
          longitude: -122.3493,
          accuracy: 25,
          altitude: null,
          altitudeAccuracy: null,
          heading: null,
          speed: null,
          toJSON: () => ({}),
        },
        timestamp: Date.now(),
        toJSON: () => ({}),
      } as GeolocationPosition);
    });

    await waitFor(() => {
      expect(searchSpy.mock.lastCall?.[0]).toMatchObject({
        cuisine: "noodles",
        origin_lat: 47.6205,
        origin_lon: -122.3493,
      });
    });

    const originSelect = screen.getByLabelText("Starting origin") as HTMLSelectElement;
    expect(originSelect.value).toBe("device");
    expect(
      screen.getByText(/My location \(47\.6205, -122\.3493\)/, { selector: "option" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/My location \(47\.6205, -122\.3493\)/, { selector: "span" }),
    ).toBeInTheDocument();

    // Switching back to UW campus updates origin select, map legend, and query params.
    await user.click(screen.getByRole("button", { name: "Use UW campus" }));
    const uwPreset = UW_ORIGIN_PRESETS[0]!;
    await waitFor(() => {
      expect(searchSpy.mock.lastCall?.[0]).toMatchObject({
        cuisine: "noodles",
        origin_lat: uwPreset.lat,
        origin_lon: uwPreset.lon,
      });
    });
    expect(originSelect.value).toBe(uwPreset.id);
    expect(
      screen.getByText(uwPreset.label, { selector: "span" }),
    ).toBeInTheDocument();
  });

  it("handles permission denied, timeout, and unavailable geolocation while preserving current origin and results", async () => {
    const user = userEvent.setup();
    const client = new MockPlacesApiClient();
    const searchSpy = vi.spyOn(client, "searchPlaces");

    let nextBehavior: "deny" | "timeout" = "deny";
    const getCurrentPosition = vi.fn<Geolocation["getCurrentPosition"]>(
      (_onSuccess, onError) => {
        onError?.({
          code: nextBehavior === "deny" ? 1 : 3,
          message: nextBehavior === "deny" ? "User denied" : "Timeout",
          PERMISSION_DENIED: 1,
          POSITION_UNAVAILABLE: 2,
          TIMEOUT: 3,
        } as GeolocationPositionError);
      },
    );
    mockGeolocation({ getCurrentPosition });

    render(<App apiClient={client} />);
    await screen.findByText("Places (9)");

    // Select UW preset and trigger search so we verify prior origin stays intact.
    const originSelect = screen.getByLabelText("Starting origin") as HTMLSelectElement;
    await user.selectOptions(originSelect, UW_ORIGIN_PRESETS[0]!.id);
    await user.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => {
      expect(searchSpy.mock.lastCall?.[0]).toMatchObject({
        origin_lat: UW_ORIGIN_PRESETS[0]!.lat,
        origin_lon: UW_ORIGIN_PRESETS[0]!.lon,
      });
    });
    const callsBeforeLocate = searchSpy.mock.calls.length;

    // 1. Permission denied
    await user.click(screen.getByRole("button", { name: "Locate me" }));
    expect(
      screen.getByText(/Location permission was denied\. You can still use UW Campus or pick a starting point on the map\./i),
    ).toBeInTheDocument();
    expect(originSelect.value).toBe(UW_ORIGIN_PRESETS[0]!.id);
    expect(searchSpy.mock.calls.length).toBe(callsBeforeLocate);

    // 2. Timeout
    nextBehavior = "timeout";
    await user.click(screen.getByRole("button", { name: "Locate me" }));
    expect(
      screen.getByText(/Location request timed out\. You can still use UW Campus or pick a starting point on the map\./i),
    ).toBeInTheDocument();
    expect(originSelect.value).toBe(UW_ORIGIN_PRESETS[0]!.id);

    // 3. Unavailable geolocation API
    mockGeolocation(undefined);
    await user.click(screen.getByRole("button", { name: "Locate me" }));
    expect(
      screen.getByText(/Browser geolocation is unavailable\. You can still use UW Campus or pick a starting point on the map\./i),
    ).toBeInTheDocument();
    expect(originSelect.value).toBe(UW_ORIGIN_PRESETS[0]!.id);
    expect(screen.getByText(/Places \(/)).toBeInTheDocument();
  });

  it("ignores late geolocation callback if user switches back to UW campus before location resolves", async () => {
    const user = userEvent.setup();
    const client = new MockPlacesApiClient();
    const searchSpy = vi.spyOn(client, "searchPlaces");

    let staleSuccess: PositionCallback | null = null;
    const getCurrentPosition = vi.fn<Geolocation["getCurrentPosition"]>(
      (onSuccess) => {
        staleSuccess = onSuccess;
      },
    );
    mockGeolocation({ getCurrentPosition });

    render(<App apiClient={client} />);
    await screen.findByText("Places (9)");

    await user.click(screen.getByRole("button", { name: "Locate me" }));
    expect(screen.getByRole("button", { name: "Locating..." })).toBeDisabled();

    // User cancels implicitly by switching to UW campus before geolocation resolves.
    await user.click(screen.getByRole("button", { name: "Use UW campus" }));
    const uwPreset = UW_ORIGIN_PRESETS[0]!;
    await waitFor(() => {
      expect(searchSpy.mock.lastCall?.[0]).toMatchObject({
        origin_lat: uwPreset.lat,
        origin_lon: uwPreset.lon,
      });
    });
    const callsAfterUwSwitch = searchSpy.mock.calls.length;

    // Late stale geolocation callback resolves now -> must be ignored.
    await act(async () => {
      staleSuccess?.({
        coords: {
          latitude: 47.6062,
          longitude: -122.3321,
          accuracy: 15,
          altitude: null,
          altitudeAccuracy: null,
          heading: null,
          speed: null,
          toJSON: () => ({}),
        },
        timestamp: Date.now(),
        toJSON: () => ({}),
      } as GeolocationPosition);
    });

    const originSelect = screen.getByLabelText("Starting origin") as HTMLSelectElement;
    expect(originSelect.value).toBe(uwPreset.id);
    expect(searchSpy.mock.calls.length).toBe(callsAfterUwSwitch);
    expect(screen.queryByText(/My location/)).not.toBeInTheDocument();
  });

  it("recenters the Leaflet map when origin coordinates change to device location and back", async () => {
    const setView = vi.fn();
    const getZoom = vi.fn(() => 13);
    const remove = vi.fn();
    const addTo = vi.fn();
    const clearLayers = vi.fn();
    const markerObj = {
      bindPopup: vi.fn().mockReturnThis(),
      bindTooltip: vi.fn().mockReturnThis(),
      on: vi.fn().mockReturnThis(),
      addTo: vi.fn().mockReturnThis(),
    };
    const fakeMap = {
      setView,
      getZoom,
      remove,
      on: vi.fn(),
      off: vi.fn(),
      fitBounds: vi.fn(),
      invalidateSize: vi.fn(),
      getContainer: vi.fn(() => document.createElement("div")),
    };
    const fakeLayer: { addTo: ReturnType<typeof vi.fn>; clearLayers: ReturnType<typeof vi.fn> } = {
      addTo: vi.fn(),
      clearLayers,
    };
    fakeLayer.addTo.mockImplementation(() => fakeLayer);

    vi.resetModules();
    vi.doMock("leaflet", () => ({
      default: {
        map: vi.fn(() => fakeMap),
        tileLayer: vi.fn(() => ({ addTo })),
        layerGroup: vi.fn(() => fakeLayer),
        marker: vi.fn(() => markerObj),
        circleMarker: vi.fn(() => markerObj),
        divIcon: vi.fn((opts: unknown) => opts),
        latLngBounds: vi.fn(() => ({ isValid: vi.fn(() => false), extend: vi.fn() })),
      },
    }));

    Object.defineProperty(navigator, "userAgent", {
      configurable: true,
      value: "Mozilla/5.0 Chrome/120.0.0.0",
    });

    const { MapViewPlaceholder: MockedMap } = await import(
      "../src/components/map/MapViewPlaceholder"
    );

    const baseMapProps = {
      searchResult: null,
      selectedPlaceId: null,
      selectedFacilityId: null,
      accessibilityState: {
        status: "idle" as const,
        data: null,
        error: null,
        lastUpdatedAt: null,
      },
      visibleFacilities: getVisibleFacilities(null, DEFAULT_PARKING_LAYER_VISIBILITY),
      parkingVisibility: DEFAULT_PARKING_LAYER_VISIBILITY,
      activeMode: "" as const,
      onSelectPlace: vi.fn(),
      onSelectFacility: vi.fn(),
    };

    const { rerender } = render(
      <MockedMap
        {...baseMapProps}
        originCoords={null}
        originSource="none"
      />,
    );

    setView.mockClear();

    rerender(
      <MockedMap
        {...baseMapProps}
        originCoords={[47.6205, -122.3493]}
        originSource="device"
      />,
    );

    expect(setView).toHaveBeenCalledWith([47.6205, -122.3493], 14);
    expect(screen.getByText(/My location \(47\.6205, -122\.3493\)/)).toBeInTheDocument();

    rerender(
      <MockedMap
        {...baseMapProps}
        originCoords={[47.6559, -122.3095]}
        originSource="preset"
      />,
    );

    expect(setView).toHaveBeenCalledWith([47.6559, -122.3095], 14);
    vi.doUnmock("leaflet");
  });
});
