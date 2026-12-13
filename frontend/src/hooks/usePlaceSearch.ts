import { useCallback, useEffect, useRef, useState } from "react";
import { isAbortError, normalizeApiError, type PlacesApiClient } from "../api";
import type { AsyncState, SearchPlacesParams, SearchResult } from "../types";

export const DEFAULT_SEARCH_PARAMS: SearchPlacesParams = {
  keyword: "",
  category: "",
  cuisine: "",
  max_price: null,
  origin_lat: null,
  origin_lon: null,
  max_distance_m: null,
  limit: 50,
  offset: 0,
};

const INITIAL_STATE: AsyncState<SearchResult> = {
  status: "idle",
  data: null,
  error: null,
  lastUpdatedAt: null,
};

export interface UsePlaceSearchOptions {
  initialParams?: SearchPlacesParams;
  autoLoad?: boolean;
}

export function usePlaceSearch(
  client: PlacesApiClient,
  options: UsePlaceSearchOptions = {},
) {
  const initialParams = {
    ...DEFAULT_SEARCH_PARAMS,
    ...options.initialParams,
  };
  const autoLoad = options.autoLoad ?? true;

  const [params, setParams] = useState<SearchPlacesParams>(initialParams);
  const [searchState, setSearchState] =
    useState<AsyncState<SearchResult>>(INITIAL_STATE);
  const [categories, setCategories] = useState<string[] | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const submittedParams = useRef(initialParams);

  const runSearch = useCallback(
    async (overrideParams?: SearchPlacesParams) => {
      const targetParams = overrideParams ?? { ...params, offset: 0 };
      submittedParams.current = targetParams;
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setSearchState((prev) => ({
        ...prev,
        status: "loading",
        error: null,
      }));

      try {
        const cuisine = targetParams.cuisine?.normalize("NFKC").trim().replace(/\s+/gu, " ").toLowerCase();
        const requestParams = cuisine === "dim sum" || cuisine === "dim_sum"
          ? { ...targetParams, cuisine: "dim_sum" }
          : targetParams;
        const result = await client.searchPlaces(requestParams, {
          signal: controller.signal,
        });
        if (controller.signal.aborted) {
          return;
        }
        if (!targetParams.keyword && !targetParams.category && !targetParams.cuisine &&
            targetParams.max_distance_m == null && targetParams.max_price == null &&
            (result.status === "results" || result.status === "empty")) {
          setCategories(result.places.length === result.total_count
            ? [...new Set(result.places.map(place => place.category))]
            : null);
        }
        setSearchState({
          status: "success",
          data: result,
          error: null,
          lastUpdatedAt: new Date().toISOString(),
        });
      } catch (err) {
        if (isAbortError(err) || controller.signal.aborted) {
          return;
        }
        setSearchState({
          status: "error",
          data: null,
          error: normalizeApiError(err),
          lastUpdatedAt: new Date().toISOString(),
        });
      }
    },
    [client, params],
  );

  const resetSearch = useCallback(() => {
    const resetParams = { ...DEFAULT_SEARCH_PARAMS, ...options.initialParams };
    setParams(resetParams);
    void runSearch(resetParams);
  }, [runSearch, options.initialParams]);

  useEffect(() => {
    if (autoLoad) {
      void runSearch(initialParams);
    }
    return () => {
      abortRef.current?.abort();
    };
    // Run initial fetch cleanly once per client change when autoLoad is enabled.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client, autoLoad]);

  return {
    categories,
    params,
    setParams,
    searchState,
    runSearch,
    goToPage: (offset: number) => void runSearch({ ...submittedParams.current, offset }),
    resetSearch,
  };
}
