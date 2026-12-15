import { useMemo } from "react";
import type { PlacesApiClient } from "../api";
import type { AccessibilityQueryParams } from "../types";
import { usePlaceResource } from "./usePlaceResource";

export function usePlaceAccessibility(
  client: PlacesApiClient,
  selectedPlaceId: string | null,
  { mode, radius_m, include_restricted_parking, include_unverified_parking, include_street_parking }: AccessibilityQueryParams,
) {
  const request = useMemo(() => {
    if (!selectedPlaceId) return null;
    return (signal: AbortSignal) => client.getPlaceAccessibility(selectedPlaceId, {
      mode, radius_m, include_restricted_parking, include_unverified_parking, include_street_parking,
    }, { signal });
  }, [client, selectedPlaceId, mode, radius_m, include_restricted_parking, include_unverified_parking, include_street_parking]);
  const { state: accessibilityState, reload } = usePlaceResource(request);
  return { accessibilityState, reload };
}
