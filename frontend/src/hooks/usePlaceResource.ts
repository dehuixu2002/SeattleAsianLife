import { useCallback, useEffect, useRef, useState } from "react";
import { isAbortError, normalizeApiError } from "../api";
import type { AsyncState } from "../types";

type Request<T> = (signal: AbortSignal) => Promise<T>;

export function usePlaceResource<T>(request: Request<T> | null) {
  const controllerRef = useRef<AbortController | null>(null);
  const [result, setResult] = useState<{
    request: Request<T>;
    state: AsyncState<T>;
  } | null>(null);

  const reload = useCallback(async () => {
    controllerRef.current?.abort();
    if (!request) {
      setResult(null);
      return;
    }
    const controller = new AbortController();
    controllerRef.current = controller;
    setResult({
      request,
      state: { status: "loading", data: null, error: null, lastUpdatedAt: null },
    });
    try {
      const data = await request(controller.signal);
      if (controller.signal.aborted) return;
      setResult({
        request,
        state: { status: "success", data, error: null, lastUpdatedAt: new Date().toISOString() },
      });
    } catch (error) {
      if (controller.signal.aborted || isAbortError(error)) return;
      setResult({
        request,
        state: {
          status: "error", data: null, error: normalizeApiError(error),
          lastUpdatedAt: new Date().toISOString(),
        },
      });
    }
  }, [request]);

  useEffect(() => {
    void reload();
    return () => controllerRef.current?.abort();
  }, [reload]);

  // A new place or query may render before the previous effect is cleaned up.
  const state: AsyncState<T> = result && result.request === request ? result.state : {
    status: request ? "loading" : "idle", data: null, error: null, lastUpdatedAt: null,
  };
  return { state, reload };
}
