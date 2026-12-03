import { useCallback, useEffect, useRef, useState } from "react";
import { isAbortError, normalizeApiError, type PlacesApiClient } from "../api";
import type { AsyncState, DataStatusResponse } from "../types";

const IDLE_DATA_STATUS: AsyncState<DataStatusResponse> = {
  status: "idle",
  data: null,
  error: null,
  lastUpdatedAt: null,
};

export function useDataStatus(client: PlacesApiClient) {
  const [dataStatusState, setDataStatusState] =
    useState<AsyncState<DataStatusResponse>>(IDLE_DATA_STATUS);
  const abortRef = useRef<AbortController | null>(null);

  const refresh = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setDataStatusState((prev) => ({
      ...prev,
      status: "loading",
      error: null,
    }));

    try {
      const response = await client.getDataStatus({
        signal: controller.signal,
      });
      if (controller.signal.aborted) {
        return;
      }
      setDataStatusState({
        status: "success",
        data: response,
        error: null,
        lastUpdatedAt: new Date().toISOString(),
      });
    } catch (err) {
      if (isAbortError(err) || controller.signal.aborted) {
        return;
      }
      setDataStatusState({
        status: "error",
        data: null,
        error: normalizeApiError(err),
        lastUpdatedAt: new Date().toISOString(),
      });
    }
  }, [client]);

  useEffect(() => {
    void refresh();
    return () => {
      abortRef.current?.abort();
    };
  }, [refresh]);

  return {
    dataStatusState,
    refresh,
  };
}
