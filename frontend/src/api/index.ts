import type { PlacesApiClient } from "./client";
import { resolveApiConfig, type ApiClientConfig } from "./config";
import { HttpPlacesApiClient, type FetchLike } from "./httpClient";
import { MockPlacesApiClient } from "./mockClient";

export * from "./client";
export * from "./config";
export * from "./errors";
export * from "./httpClient";
export * from "./mockClient";

export interface CreatePlacesApiClientOptions extends Partial<ApiClientConfig> {
  fetchImpl?: FetchLike;
}

export function createPlacesApiClient(
  options: CreatePlacesApiClientOptions = {},
): PlacesApiClient {
  const config = resolveApiConfig(
    import.meta.env as Record<string, unknown>,
    options,
  );
  if (config.mode === "live") {
    return new HttpPlacesApiClient(config.apiBaseUrl, options.fetchImpl);
  }
  return new MockPlacesApiClient();
}
