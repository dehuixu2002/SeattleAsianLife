import { useCallback, useRef, useState } from "react";
import { isAbortError, normalizeApiError, type PlacesApiClient } from "../api";
import type {
  AiOriginContext,
  AiParsedFilters,
  AiRelaxationOption,
  AiSearchRequest,
  AiSearchResponse,
} from "../types";

export interface AiSearchState {
  status: "idle" | "loading" | "ready" | "error";
  response: AiSearchResponse | null;
  draftFilters: AiParsedFilters | null;
  error: string | null;
}

const INITIAL_AI_STATE: AiSearchState = {
  status: "idle",
  response: null,
  draftFilters: null,
  error: null,
};

export function useAiSearch(client: PlacesApiClient) {
  const [aiState, setAiState] = useState<AiSearchState>(INITIAL_AI_STATE);
  const abortRef = useRef<AbortController | null>(null);
  const draftRef = useRef<AiParsedFilters | null>(null);
  draftRef.current = aiState.draftFilters;

  const submitAiSearch = useCallback(
    async (
      query: string,
      options: {
        originContext: AiOriginContext;
        executionOrigin?: AiSearchRequest["execution_origin"];
        includeRestrictedParking: boolean;
        includeUnverifiedParking: boolean;
      },
    ): Promise<AiSearchResponse | null> => {
      const trimmed = query.trim();
      if (!trimmed) {
        setAiState((prev) => ({
          ...prev,
          status: "error",
          error: "Enter a Chinese or English request for AI Search.",
        }));
        return null;
      }
      if (!client.aiSearch) {
        setAiState((prev) => ({
          ...prev,
          status: "error",
          error: "AI Search is unavailable in the current client configuration.",
        }));
        return null;
      }

      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setAiState((prev) => ({
        ...prev,
        status: "loading",
        error: null,
      }));

      try {
        const response = await client.aiSearch(
          {
            query: trimmed,
            origin_context: options.originContext,
            execution_origin: options.executionOrigin,
            previous_filters: draftRef.current,
            include_restricted_parking: options.includeRestrictedParking,
            include_unverified_parking: options.includeUnverifiedParking,
          },
          { signal: controller.signal },
        );
        if (controller.signal.aborted) {
          return null;
        }
        const nextDraft =
          response.status === "model_error" || response.status === "validation_error"
            ? draftRef.current
            : response.parsed_filters;
        setAiState({
          status: "ready",
          response,
          draftFilters: nextDraft,
          error: response.error_message,
        });
        return response;
      } catch (err) {
        if (isAbortError(err) || controller.signal.aborted) {
          return null;
        }
        const normalized = normalizeApiError(err);
        setAiState((prev) => ({
          ...prev,
          status: "error",
          error: normalized.message,
        }));
        return null;
      }
    },
    [client],
  );

  const updateDraftFilters = useCallback(
    (updater: (current: AiParsedFilters) => AiParsedFilters) => {
      setAiState((prev) => {
        if (!prev.draftFilters) {
          return prev;
        }
        return {
          ...prev,
          draftFilters: updater(prev.draftFilters),
        };
      });
    },
    [],
  );

  const markRelaxationApplied = useCallback((option: AiRelaxationOption) => {
    setAiState((prev) => ({
      ...prev,
      draftFilters: option.filters,
      response: prev.response
        ? {
            ...prev.response,
            parsed_filters: option.filters,
            relaxations: [],
          }
        : null,
    }));
  }, []);

  const clearAiSearch = useCallback(() => {
    abortRef.current?.abort();
    setAiState(INITIAL_AI_STATE);
  }, []);

  return {
    aiState,
    submitAiSearch,
    updateDraftFilters,
    markRelaxationApplied,
    clearAiSearch,
  };
}
