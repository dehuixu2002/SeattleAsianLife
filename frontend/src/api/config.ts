export type ApiClientMode = "mock" | "live";

export interface ApiClientConfig {
  mode: ApiClientMode;
  apiBaseUrl: string;
}

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

/** Accept an origin or proxy prefix, optionally ending with /api or /api/v1. */
export function normalizeApiBaseUrl(value: string): string {
  const base = value.trim().replace(/\/+$/, "");
  const origin = /^https?:\/\/[^/]+/iu.exec(base)?.[0] ?? "";
  const mount = base.slice(origin.length).replace(/\/api(?:\/v1)?$/u, "");
  return origin + mount;
}

function parseBooleanFlag(raw: unknown, fallback: boolean): boolean {
  if (typeof raw === "boolean") {
    return raw;
  }
  if (typeof raw !== "string") {
    return fallback;
  }
  const normalized = raw.trim().toLowerCase();
  if (normalized === "") {
    return fallback;
  }
  if (normalized === "false" || normalized === "0" || normalized === "no") {
    return false;
  }
  if (normalized === "true" || normalized === "1" || normalized === "yes") {
    return true;
  }
  return fallback;
}

/**
 * Resolve API client mode and base URL from environment values.
 * Defaults safely to deterministic Mock mode (`VITE_USE_MOCK_API=true`)
 * so local development works before the FastAPI backend is running.
 */
export function resolveApiConfig(
  env: Record<string, unknown> = import.meta.env as Record<string, unknown>,
  overrides?: Partial<ApiClientConfig>,
): ApiClientConfig {
  const useMock = parseBooleanFlag(env.VITE_USE_MOCK_API, true);
  const rawBaseUrl =
    typeof env.VITE_API_BASE_URL === "string"
      ? env.VITE_API_BASE_URL
      : DEFAULT_API_BASE_URL;

  return {
    mode: overrides?.mode ?? (useMock ? "mock" : "live"),
    apiBaseUrl: normalizeApiBaseUrl(overrides?.apiBaseUrl ?? rawBaseUrl),
  };
}
