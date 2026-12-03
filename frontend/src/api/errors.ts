import type { ApiErrorEnvelope, ApiErrorPayload } from "../types";

export class ApiClientError extends Error {
  readonly payload: ApiErrorPayload;

  constructor(payload: ApiErrorPayload) {
    super(payload.message);
    this.name = "ApiClientError";
    this.payload = payload;
  }
}

export function isAbortError(error: unknown): boolean {
  if (error instanceof DOMException && error.name === "AbortError") {
    return true;
  }
  return (
    typeof error === "object" &&
    error !== null &&
    "name" in error &&
    (error as { name?: unknown }).name === "AbortError"
  );
}

export function isApiErrorEnvelope(value: unknown): value is ApiErrorEnvelope {
  if (typeof value !== "object" || value === null || !("error" in value)) {
    return false;
  }
  const err = (value as { error?: unknown }).error;
  if (typeof err !== "object" || err === null || Array.isArray(err)) return false;
  const { code, message, details } = err as Record<string, unknown>;
  return typeof code === "string" && typeof message === "string" &&
    (details === undefined || (
      Array.isArray(details) && details.every((entry: unknown) => {
        if (typeof entry !== "object" || entry === null || Array.isArray(entry)) return false;
        const { field, reason } = entry as Record<string, unknown>;
        return typeof reason === "string" &&
          (field === undefined || field === null || typeof field === "string");
      })
    ));
}

export function normalizeApiError(error: unknown): ApiErrorPayload {
  if (error instanceof ApiClientError) {
    return error.payload;
  }
  if (isApiErrorEnvelope(error)) {
    return error.error;
  }
  if (error instanceof Error) {
    return {
      code: "UNEXPECTED_CLIENT_ERROR",
      message: error.message || "Unexpected client error.",
    };
  }
  return {
    code: "UNKNOWN_ERROR",
    message: "An unknown error occurred.",
  };
}
