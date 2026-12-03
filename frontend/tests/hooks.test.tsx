import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  MockPlacesApiClient,
  SIMULATED_ERROR_QUERY,
  type PlacesApiClient,
} from "../src/api";
import { useDataStatus, usePlaceDetail, usePlaceSearch } from "../src/hooks";
import { SYNTHETIC_DATA_STATUS, SYNTHETIC_PLACES } from "../src/mocks/data";
import type { SearchResult } from "../src/types";

describe("Frontend data hooks", () => {
  it("loads search results and recovers cleanly from simulated errors", async () => {
    const client = new MockPlacesApiClient();
    const { result } = renderHook(() => usePlaceSearch(client));

    await waitFor(() => {
      expect(result.current.searchState.status).toBe("success");
    });
    expect(result.current.searchState.data?.total_count).toBe(
      SYNTHETIC_PLACES.length,
    );

    await act(async () => {
      await result.current.runSearch({ keyword: SIMULATED_ERROR_QUERY });
    });
    expect(result.current.searchState.status).toBe("error");
    expect(result.current.searchState.error?.code).toBe("SEARCH_BACKEND_ERROR");

    await act(async () => {
      result.current.resetSearch();
    });
    await waitFor(() => {
      expect(result.current.searchState.status).toBe("success");
    });
  });

  it("cancels stale in-flight search requests cleanly with AbortController", async () => {
    const baseClient = new MockPlacesApiClient();
    let callCount = 0;

    const slowThenFastClient: PlacesApiClient = {
      mode: "mock",
      getPlaceDetail: baseClient.getPlaceDetail.bind(baseClient),
      getPlaceInspections: baseClient.getPlaceInspections.bind(baseClient),
      getPlaceAccessibility: baseClient.getPlaceAccessibility.bind(baseClient),
      getHealth: baseClient.getHealth.bind(baseClient),
      getDataStatus: baseClient.getDataStatus.bind(baseClient),
      searchPlaces: vi.fn<PlacesApiClient["searchPlaces"]>((params, options) => {
        callCount += 1;
        if (callCount === 1) {
          return new Promise<SearchResult>((resolve, reject) => {
            options?.signal?.addEventListener("abort", () => {
              reject(new DOMException("Aborted", "AbortError"));
            });
            setTimeout(() => {
              void baseClient.searchPlaces(params).then(resolve);
            }, 50);
          });
        }
        return baseClient.searchPlaces({ cuisine: "bakery" }, options);
      }),
    };

    const { result } = renderHook(() =>
      usePlaceSearch(slowThenFastClient, { autoLoad: false }),
    );

    await act(async () => {
      const first = result.current.runSearch({ keyword: "noodle" });
      const second = result.current.runSearch({ cuisine: "bakery" });
      await Promise.all([first, second]);
    });

    await waitFor(() => {
      expect(result.current.searchState.status).toBe("success");
    });
    expect(result.current.searchState.data?.places).toHaveLength(1);
    expect(result.current.searchState.data?.places[0]?.place_id).toBe(
      "sal_syn_bakeshop_002",
    );
  });

  it("loads place detail and inspections when selectedPlaceId changes and clears on null", async () => {
    const client = new MockPlacesApiClient();
    const { result, rerender } = renderHook(
      ({ placeId }: { placeId: string | null }) =>
        usePlaceDetail(client, placeId),
      { initialProps: { placeId: "sal_syn_mikes_001" as string | null } },
    );

    await waitFor(() => {
      expect(result.current.detailState.status).toBe("success");
      expect(result.current.inspectionState.status).toBe("success");
    });
    expect(result.current.detailState.data?.place.name).toBe(
      "SYNTHETIC: King Noodle House",
    );

    rerender({ placeId: null });
    expect(result.current.detailState.status).toBe("idle");
    expect(result.current.detailState.data).toBeNull();
  });

  it("loads system data status via useDataStatus", async () => {
    const client = new MockPlacesApiClient();
    const { result } = renderHook(() => useDataStatus(client));

    await waitFor(() => {
      expect(result.current.dataStatusState.status).toBe("success");
    });
    expect(result.current.dataStatusState.data?.sources.length).toBe(
      SYNTHETIC_DATA_STATUS.sources.length,
    );
  });
});
