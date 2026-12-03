import { useCallback, useEffect, useRef, useState } from "react";
import { isAbortError, normalizeApiError, type PlacesApiClient } from "../api";
import type {
  AsyncState,
  InspectionHistoryResult,
  PlaceDetailSummary,
} from "../types";

const IDLE_DETAIL: AsyncState<PlaceDetailSummary> = {
  status: "idle",
  data: null,
  error: null,
  lastUpdatedAt: null,
};

const IDLE_INSPECTIONS: AsyncState<InspectionHistoryResult> = {
  status: "idle",
  data: null,
  error: null,
  lastUpdatedAt: null,
};

export function usePlaceDetail(
  client: PlacesApiClient,
  selectedPlaceId: string | null,
) {
  const [detailState, setDetailState] =
    useState<AsyncState<PlaceDetailSummary>>(IDLE_DETAIL);
  const [inspectionState, setInspectionState] =
    useState<AsyncState<InspectionHistoryResult>>(IDLE_INSPECTIONS);
  const abortRef = useRef<AbortController | null>(null);

  const loadPlace = useCallback(
    async (placeId: string | null) => {
      abortRef.current?.abort();

      if (!placeId) {
        setDetailState(IDLE_DETAIL);
        setInspectionState(IDLE_INSPECTIONS);
        return;
      }

      const controller = new AbortController();
      abortRef.current = controller;

      setDetailState({
        status: "loading",
        data: null,
        error: null,
        lastUpdatedAt: null,
      });
      setInspectionState({
        status: "loading",
        data: null,
        error: null,
        lastUpdatedAt: null,
      });

      const [detailOutcome, inspectionOutcome] = await Promise.allSettled([
        client.getPlaceDetail(placeId, { signal: controller.signal }),
        client.getPlaceInspections(placeId, { signal: controller.signal }),
      ]);

      if (controller.signal.aborted) {
        return;
      }

      const timestamp = new Date().toISOString();

      if (detailOutcome.status === "fulfilled") {
        setDetailState({
          status: "success",
          data: detailOutcome.value,
          error: null,
          lastUpdatedAt: timestamp,
        });
      } else if (!isAbortError(detailOutcome.reason)) {
        setDetailState({
          status: "error",
          data: null,
          error: normalizeApiError(detailOutcome.reason),
          lastUpdatedAt: timestamp,
        });
      }

      if (inspectionOutcome.status === "fulfilled") {
        setInspectionState({
          status: "success",
          data: inspectionOutcome.value,
          error: null,
          lastUpdatedAt: timestamp,
        });
      } else if (!isAbortError(inspectionOutcome.reason)) {
        setInspectionState({
          status: "error",
          data: null,
          error: normalizeApiError(inspectionOutcome.reason),
          lastUpdatedAt: timestamp,
        });
      }
    },
    [client],
  );

  useEffect(() => {
    void loadPlace(selectedPlaceId);
    return () => {
      abortRef.current?.abort();
    };
  }, [selectedPlaceId, loadPlace]);

  const reload = useCallback(() => {
    void loadPlace(selectedPlaceId);
  }, [loadPlace, selectedPlaceId]);

  return {
    detailState,
    inspectionState,
    reload,
  };
}
