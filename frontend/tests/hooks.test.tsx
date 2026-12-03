import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  MockPlacesApiClient,
  SIMULATED_ERROR_QUERY,
  type PlacesApiClient,
} from "../src/api";
import { useDataStatus, usePlaceAccessibility, usePlaceDetail, usePlaceSearch } from "../src/hooks";
import { SYNTHETIC_DATA_STATUS, SYNTHETIC_PLACES } from "../src/mocks/data";
import type { AccessibilityQueryParams, SearchResult } from "../src/types";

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

it("renders details while inspection is pending and ignores stale inspection errors", async () => {
  const client = new MockPlacesApiClient();
  let rejectOld: (error: Error) => void = () => {};
  const delayed = new Promise<never>((_, reject) => { rejectOld = reject; });
  const inspection = await client.getPlaceInspections("sal_osm_node_900001");
  const spy = vi.spyOn(client, "getPlaceInspections")
    .mockReturnValueOnce(delayed).mockResolvedValueOnce(inspection);
  const { result, rerender } = renderHook(
    ({ placeId }) => usePlaceDetail(client, placeId),
    { initialProps: { placeId: "sal_syn_mikes_001" } },
  );
  await waitFor(() => expect(result.current.detailState.status).toBe("success"));
  expect(result.current.inspectionState.status).toBe("loading");
  rerender({ placeId: inspection.place_id });
  expect(result.current.detailState.data).toBeNull();
  await waitFor(() => expect(result.current.inspectionState.data).toBe(inspection));
  await act(async () => rejectOld(new Error("Old place failed")));
  expect(spy.mock.calls[0]?.[1]?.signal?.aborted).toBe(true);
  expect(result.current.inspectionState.data).toBe(inspection);
});

it("ignores old accessibility responses after a filter change even when cancellation is ignored", async () => {
  const client = new MockPlacesApiClient();
  const placeId = "sal_osm_node_900001";
  const first = await client.getPlaceAccessibility(placeId, { mode: "walking" });
  const next = await client.getPlaceAccessibility(placeId, { mode: "driving", radius_m: 0 });
  let completeFirst: (value: typeof first) => void = () => {};
  const delayed = new Promise<typeof first>((resolve) => { completeFirst = resolve; });
  const spy = vi.spyOn(client, "getPlaceAccessibility")
    .mockReturnValueOnce(delayed).mockResolvedValueOnce(next);
  const { result, rerender } = renderHook(
    (params: AccessibilityQueryParams) => usePlaceAccessibility(client, placeId, params),
    { initialProps: { mode: "walking" } },
  );
  rerender({ mode: "driving", radius_m: 0, include_unverified_parking: false });
  await waitFor(() => expect(result.current.accessibilityState.data).toBe(next));
  expect(spy).toHaveBeenLastCalledWith(placeId, {
    mode: "driving", radius_m: 0, include_unverified_parking: false,
  }, expect.objectContaining({ signal: expect.any(AbortSignal) }));
  await act(async () => completeFirst(first));
  expect(spy.mock.calls[0]?.[2]?.signal?.aborted).toBe(true);
  expect(result.current.accessibilityState.data).toBe(next);
});
