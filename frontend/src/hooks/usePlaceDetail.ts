import { useCallback, useMemo } from "react";
import type { PlacesApiClient } from "../api";
import { usePlaceResource } from "./usePlaceResource";

export function usePlaceDetail(client: PlacesApiClient, selectedPlaceId: string | null) {
  const requestDetail = useMemo(() => selectedPlaceId
    ? (signal: AbortSignal) => client.getPlaceDetail(selectedPlaceId, { signal })
    : null, [client, selectedPlaceId]);
  const requestInspections = useMemo(() => selectedPlaceId
    ? (signal: AbortSignal) => client.getPlaceInspections(selectedPlaceId, { signal })
    : null, [client, selectedPlaceId]);
  const { state: detailState, reload: reloadDetail } = usePlaceResource(requestDetail);
  const { state: inspectionState, reload: reloadInspections } = usePlaceResource(requestInspections);

  const reload = useCallback(() => {
    void reloadDetail();
    void reloadInspections();
  }, [reloadDetail, reloadInspections]);

  return { detailState, inspectionState, reload };
}
