import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { HttpPlacesApiClient, MockPlacesApiClient } from "../src/api";
import { SYNTHETIC_PLACES } from "../src/mocks/data";
import { DISTANCE_CAVEAT, DISTANCE_UNIT, type AiSearchResponse } from "../src/types";

const originalGeolocation = Object.getOwnPropertyDescriptor(
  navigator,
  "geolocation",
);

afterEach(() => {
  if (originalGeolocation) {
    Object.defineProperty(navigator, "geolocation", originalGeolocation);
  } else {
    Reflect.deleteProperty(navigator, "geolocation");
  }
  vi.restoreAllMocks();
});

describe("AI Search inside Search page", () => {
  it("runs AI Search only on click, renders editable parsed filters, and applies user edits to shared search", async () => {
    const user = userEvent.setup();
    const client = new MockPlacesApiClient();
    const sushiPlace = {
      ...SYNTHETIC_PLACES[0]!,
      place_id: "ai_sushi_1",
      name: "UW Sushi Spot",
      cuisine: "sushi",
      price: 18,
      latitude: 47.658,
      longitude: -122.312,
      distance_m: 310,
    };
    const searchSpy = vi.spyOn(client, "searchPlaces");
    const aiSpy = vi.spyOn(client, "aiSearch").mockResolvedValue({
      status: "ok",
      parsed_filters: {
        keyword: null,
        category: null,
        cuisine: "sushi",
        max_price: 25,
        origin_id: "uw-red-square",
        max_distance_m: 1000,
        facility_preference: null,
        accessibility_radius_m: 500,
      },
      search_result: {
        status: "results",
        places: [sushiPlace],
        total_count: 1,
        returned_count: 1,
        limit: 50,
        offset: 0,
        distance_unit: DISTANCE_UNIT,
        origin: [47.6559, -122.3095],
        distance_caveat: DISTANCE_CAVEAT,
      },
      explanation: "在 UW Campus (Red Square) 条件下共找到 1 家符合硬约束的地点。",
      facility_evidence: [],
      relaxations: [],
      warnings: [],
      unverifiable_notices: [],
      missing_location_options: [],
      origin_label: "UW Campus (Red Square)",
      trace: {
        model: "stub-model",
        tools_called: ["search_places"],
        tool_calls_used: 1,
        max_tool_calls: 8,
        duration_ms: 12.5,
        error_type: null,
      },
      error_message: null,
    });

    render(<App apiClient={client} />);
    await screen.findByText("Places (9)");

    // Never invokes AI Search automatically on initial page load.
    expect(aiSpy).not.toHaveBeenCalled();

    const aiSection = screen.getByLabelText("AI Search assistant");
    await user.type(
      within(aiSection).getByLabelText("AI Search (中文 / English)"),
      "UW 附近 1 公里、$25 以内吃寿司",
    );
    await user.click(within(aiSection).getByRole("button", { name: "AI Search" }));

    await waitFor(() => {
      expect(aiSpy).toHaveBeenCalledTimes(1);
    });
    expect(await screen.findByText("UW Sushi Spot")).toBeInTheDocument();
    expect(screen.getByText("Places (1)")).toBeInTheDocument();
    expect(screen.getByText("UW Red Square", { selector: "span" })).toBeInTheDocument();
    expect((screen.getByLabelText("Cuisine token") as HTMLInputElement).value).toBe("sushi");
    expect((screen.getByLabelText("Max price ($)") as HTMLInputElement).value).toBe("25");
    expect((screen.getByLabelText("Search radius (m)") as HTMLInputElement).value).toBe("1000");

    // Parsed filter draft is editable and syncs to shared search when applied.
    const draftPrice = within(aiSection).getByLabelText("AI parsed max price ($)");
    await user.clear(draftPrice);
    await user.type(draftPrice, "35");
    await user.click(within(aiSection).getByRole("button", { name: "Apply edited filters" }));

    await waitFor(() => {
      expect(searchSpy.mock.lastCall?.[0]).toMatchObject({
        cuisine: "sushi",
        max_price: 35,
        max_distance_m: 1000,
        origin_lat: 47.6559,
        origin_lon: -122.3095,
      });
    });
  });

  it("prompts Locate me when near-me lacks device coords, then searches with located coords and distinguishes facility evidence", async () => {
    const user = userEvent.setup();
    const client = new MockPlacesApiClient();

    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: {
        getCurrentPosition: vi.fn((onSuccess: PositionCallback) => {
          onSuccess({
            coords: {
              latitude: 47.598,
              longitude: -122.323,
              accuracy: 20,
              altitude: null,
              altitudeAccuracy: null,
              heading: null,
              speed: null,
              toJSON: () => ({}),
            },
            timestamp: Date.now(),
            toJSON: () => ({}),
          } as GeolocationPosition);
        }),
      },
    });

    const aiSpy = vi
      .spyOn(client, "aiSearch")
      .mockResolvedValueOnce({
        status: "needs_location",
        parsed_filters: {
          keyword: null,
          category: null,
          cuisine: "dim_sum",
          max_price: null,
          origin_id: "device_location",
          max_distance_m: null,
          facility_preference: "cycling",
          accessibility_radius_m: 500,
        },
        search_result: null,
        explanation: "请点击 Locate me 或在地图上手动选点。",
        facility_evidence: [],
        relaxations: [],
        warnings: [],
        unverifiable_notices: [],
        missing_location_options: ["locate_me", "pick_on_map"],
        origin_label: "Current location (not set)",
        trace: {
          model: "stub-model",
          tools_called: [],
          tool_calls_used: 0,
          max_tool_calls: 8,
          duration_ms: 8,
          error_type: null,
        },
        error_message: null,
      })
      .mockResolvedValueOnce({
        status: "ok",
        parsed_filters: {
          keyword: null,
          category: null,
          cuisine: "dim_sum",
          max_price: null,
          origin_id: "device_location",
          max_distance_m: null,
          facility_preference: "cycling",
          accessibility_radius_m: 500,
        },
        search_result: {
          status: "results",
          places: [SYNTHETIC_PLACES[0]!],
          total_count: 1,
          returned_count: 1,
          limit: 50,
          offset: 0,
          distance_unit: DISTANCE_UNIT,
          origin: [47.598, -122.323],
          distance_caveat: DISTANCE_CAVEAT,
        },
        explanation: "已核查自行车架设施可用性。",
        facility_evidence: [
          {
            place_id: "p_confirmed",
            place_name: "Jade Garden",
            preference: "cycling",
            evidence_status: "confirmed",
            matched_count: 2,
            nearest_distance_m: 45,
            facility_names: ["King St Bike Rack"],
            category_status: "available",
            summary: "Confirmed: 2 bicycle racks within 500 m.",
            accessibility: null,
          },
          {
            place_id: "p_unknown",
            place_name: "Harbor Tea",
            preference: "cycling",
            evidence_status: "unknown",
            matched_count: 0,
            nearest_distance_m: null,
            facility_names: [],
            category_status: "empty",
            summary: "0 bicycle racks within 500 m.",
            accessibility: null,
          },
          {
            place_id: "p_error",
            place_name: "City Dim Sum",
            preference: "cycling",
            evidence_status: "source_error",
            matched_count: 0,
            nearest_distance_m: null,
            facility_names: [],
            category_status: "not_loaded",
            summary: "bicycle_parking source is not_loaded.",
            accessibility: null,
          },
        ],
        relaxations: [],
        warnings: [],
        unverifiable_notices: [],
        missing_location_options: [],
        origin_label: "My location (47.5980, -122.3230)",
        trace: {
          model: "stub-model",
          tools_called: ["search_places", "get_destination_accessibility:p_confirmed"],
          tool_calls_used: 2,
          max_tool_calls: 8,
          duration_ms: 15,
          error_type: null,
        },
        error_message: null,
      });

    render(<App apiClient={client} />);
    await screen.findByText("Places (9)");

    const aiSection = screen.getByLabelText("AI Search assistant");
    const aiInput = within(aiSection).getByLabelText("AI Search (中文 / English)");
    await user.type(aiInput, "我附近找点心，优先有自行车架");
    await user.click(within(aiSection).getByRole("button", { name: "AI Search" }));

    // Existing results remain undisturbed while prompting for location.
    expect(await within(aiSection).findByText(/请点击 Locate me/)).toBeInTheDocument();
    expect(screen.getByText("Places (9)")).toBeInTheDocument();

    // User chooses Locate me inside the AI panel prompt.
    await user.click(within(aiSection).getByRole("button", { name: "Locate me" }));

    // Re-running AI Search sends device_location context flag & coords cleanly.
    await user.click(within(aiSection).getByRole("button", { name: "AI Search" }));
    await waitFor(() => {
      expect(aiSpy).toHaveBeenCalledTimes(2);
    });
    expect(aiSpy.mock.calls[1]?.[0].origin_context).toMatchObject({
      active_origin_id: "device_location",
      has_device_location: true,
    });
    expect(aiSpy.mock.calls[1]?.[0].execution_origin).toMatchObject({
      device_lat: 47.598,
      device_lon: -122.323,
    });

    expect(await within(aiSection).findByText("Confirmed")).toBeInTheDocument();
    expect(within(aiSection).getByText("Unknown")).toBeInTheDocument();
    expect(within(aiSection).getByText("Source error")).toBeInTheDocument();
  });

  it("shows zero-result relaxations with counts and applies only when user clicks Apply, plus preserves follow-up filters", async () => {
    const user = userEvent.setup();
    const client = new MockPlacesApiClient();
    const searchSpy = vi.spyOn(client, "searchPlaces");

    const aiSpy = vi
      .spyOn(client, "aiSearch")
      .mockResolvedValueOnce({
        status: "empty",
        parsed_filters: {
          keyword: null,
          category: null,
          cuisine: "sushi",
          max_price: 25,
          origin_id: "uw-red-square",
          max_distance_m: 100,
          facility_preference: null,
          accessibility_radius_m: 500,
        },
        search_result: {
          status: "empty",
          places: [],
          total_count: 0,
          returned_count: 0,
          limit: 50,
          offset: 0,
          distance_unit: DISTANCE_UNIT,
          origin: [47.6559, -122.3095],
          distance_caveat: DISTANCE_CAVEAT,
          message: "No places matched.",
        },
        explanation: "Found 0 places matching all strict filters.",
        facility_evidence: [],
        relaxations: [
          {
            id: "widen-radius",
            label: "Widen radius to 2000 m (+3 places found)",
            changed_field: "max_distance_m",
            extra_count: 3,
            filters: {
              keyword: null,
              category: null,
              cuisine: "sushi",
              max_price: 25,
              origin_id: "uw-red-square",
              max_distance_m: 2000,
              facility_preference: null,
              accessibility_radius_m: 500,
            },
          },
        ],
        warnings: [],
        unverifiable_notices: [
          "Travel times (such as walking minutes) cannot be verified: data only measures straight-line geographic distance in meters.",
        ],
        missing_location_options: [],
        origin_label: "UW Campus (Red Square)",
        trace: {
          model: "stub-model",
          tools_called: ["search_places", "search_places:widen-radius"],
          tool_calls_used: 2,
          max_tool_calls: 8,
          duration_ms: 10,
          error_type: null,
        },
        error_message: null,
      })
      .mockResolvedValueOnce({
        status: "ok",
        parsed_filters: {
          keyword: null,
          category: null,
          cuisine: "sushi",
          max_price: 30,
          origin_id: "uw-red-square",
          max_distance_m: 2000,
          facility_preference: null,
          accessibility_radius_m: 500,
        },
        search_result: {
          status: "results",
          places: [SYNTHETIC_PLACES[0]!],
          total_count: 1,
          returned_count: 1,
          limit: 50,
          offset: 0,
          distance_unit: DISTANCE_UNIT,
          origin: [47.6559, -122.3095],
          distance_caveat: DISTANCE_CAVEAT,
        },
        explanation: "Updated budget to $30.",
        facility_evidence: [],
        relaxations: [],
        warnings: [],
        unverifiable_notices: [],
        missing_location_options: [],
        origin_label: "UW Campus (Red Square)",
        trace: {
          model: "stub-model",
          tools_called: ["search_places"],
          tool_calls_used: 1,
          max_tool_calls: 8,
          duration_ms: 9,
          error_type: null,
        },
        error_message: null,
      });

    render(<App apiClient={client} />);
    await screen.findByText("Places (9)");

    const aiSection = screen.getByLabelText("AI Search assistant");
    const aiInput = within(aiSection).getByLabelText("AI Search (中文 / English)");
    await user.type(aiInput, "UW 100m sushi under $25 walking 10 min");
    await user.click(within(aiSection).getByRole("button", { name: "AI Search" }));

    expect(
      await within(aiSection).findByText("Widen radius to 2000 m (+3 places found)"),
    ).toBeInTheDocument();
    expect(within(aiSection).getByText(/Travel times.*cannot be verified/i)).toBeInTheDocument();
    // Filter radius stays 100 until user confirms Apply.
    expect((screen.getByLabelText("Search radius (m)") as HTMLInputElement).value).toBe("100");
    expect(screen.getByText("Places (0)")).toBeInTheDocument();

    await user.click(within(aiSection).getByRole("button", { name: "Apply" }));
    await waitFor(() => {
      expect(searchSpy.mock.lastCall?.[0]).toMatchObject({
        cuisine: "sushi",
        max_price: 25,
        max_distance_m: 2000,
        origin_lat: 47.6559,
        origin_lon: -122.3095,
      });
    });

    // Follow-up query sends previous_filters and preserves non-modified filters.
    await user.clear(aiInput);
    await user.type(aiInput, "预算改成 $30");
    await user.click(within(aiSection).getByRole("button", { name: "AI Search" }));

    await waitFor(() => {
      expect(aiSpy).toHaveBeenCalledTimes(2);
    });
    expect(aiSpy.mock.calls[1]?.[0].previous_filters).toMatchObject({
      cuisine: "sushi",
      max_price: 25,
      max_distance_m: 2000,
      origin_id: "uw-red-square",
    });
    expect((screen.getByLabelText("Max price ($)") as HTMLInputElement).value).toBe("30");
    expect((screen.getByLabelText("Cuisine token") as HTMLInputElement).value).toBe("sushi");
  });

  it("keeps standard search and Locate me working if AI Search returns a model error", async () => {
    const user = userEvent.setup();
    const client = new MockPlacesApiClient();
    const searchSpy = vi.spyOn(client, "searchPlaces");

    vi.spyOn(client, "aiSearch").mockResolvedValue({
      status: "model_error",
      parsed_filters: {
        keyword: null,
        category: null,
        cuisine: null,
        max_price: null,
        origin_id: "none",
        max_distance_m: null,
        facility_preference: null,
        accessibility_radius_m: 500,
      },
      search_result: null,
      explanation: "AI model request timed out.",
      facility_evidence: [],
      relaxations: [],
      warnings: [],
      unverifiable_notices: [],
      missing_location_options: [],
      origin_label: null,
      trace: {
        model: "gpt-4o-mini",
        tools_called: [],
        tool_calls_used: 0,
        max_tool_calls: 8,
        duration_ms: 15000,
        error_type: "model_timeout",
      },
      error_message: "AI model request timed out.",
    });

    render(<App apiClient={client} />);
    await screen.findByText("Places (9)");

    const aiSection = screen.getByLabelText("AI Search assistant");
    await user.type(
      within(aiSection).getByLabelText("AI Search (中文 / English)"),
      "find sushi near UW",
    );
    await user.click(within(aiSection).getByRole("button", { name: "AI Search" }));

    expect(await within(aiSection).findByRole("alert")).toHaveTextContent(
      /AI model request timed out.*Standard Search filters and Locate me remain available/i,
    );

    // Normal search still works cleanly.
    await user.type(screen.getByLabelText("Cuisine token"), "noodles");
    await user.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => {
      expect(searchSpy.mock.lastCall?.[0]).toMatchObject({ cuisine: "noodles" });
    });
    await screen.findByText("Places (2)");
  });

  it("posts JSON to /api/v1/ai-search and validates the response schema in HttpPlacesApiClient", async () => {
    const payload: AiSearchResponse = {
      status: "ok",
      parsed_filters: {
        keyword: null,
        category: null,
        cuisine: "sushi",
        max_price: 25,
        origin_id: "uw-red-square",
        max_distance_m: 1000,
        facility_preference: null,
        accessibility_radius_m: 500,
      },
      search_result: {
        status: "empty",
        places: [],
        total_count: 0,
        returned_count: 0,
        limit: 50,
        offset: 0,
        distance_unit: DISTANCE_UNIT,
        origin: [47.6559, -122.3095],
        distance_caveat: DISTANCE_CAVEAT,
      },
      explanation: "Found 0 places.",
      facility_evidence: [],
      relaxations: [],
      warnings: [],
      unverifiable_notices: [],
      missing_location_options: [],
      origin_label: "UW Campus (Red Square)",
      trace: {
        model: "stub-model",
        tools_called: ["search_places"],
        tool_calls_used: 1,
        max_tool_calls: 8,
        duration_ms: 5,
        error_type: null,
      },
      error_message: null,
    };
    const fetchSpy = vi.fn(async () => Response.json(payload));
    const httpClient = new HttpPlacesApiClient("", fetchSpy);

    const response = await httpClient.aiSearch({
      query: "UW 附近 1 公里、$25 以内吃寿司",
      origin_context: {
        active_origin_id: "none",
        active_origin_label: null,
        has_device_location: false,
        has_map_origin: false,
      },
    });

    expect(response.parsed_filters.cuisine).toBe("sushi");
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/v1/ai-search",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({
          "Content-Type": "application/json",
        }),
      }),
    );
  });
});
