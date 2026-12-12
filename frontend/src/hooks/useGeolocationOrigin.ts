import { useCallback, useRef, useState } from "react";

export type GeolocationStatus =
  | "idle"
  | "locating"
  | "success"
  | "denied"
  | "timeout"
  | "unavailable"
  | "error";

export interface GeolocationState {
  status: GeolocationStatus;
  message: string | null;
}

export const GEOLOCATION_TIMEOUT_MS = 10_000;

const FALLBACK_HINT =
  "You can still use UW Campus or pick a starting point on the map.";

export function useGeolocationOrigin() {
  const [state, setState] = useState<GeolocationState>({
    status: "idle",
    message: null,
  });
  const requestIdRef = useRef(0);

  const cancel = useCallback(() => {
    requestIdRef.current += 1;
    setState((prev) =>
      prev.status === "locating" ? { status: "idle", message: null } : prev,
    );
  }, []);

  const clearStatus = useCallback(() => {
    requestIdRef.current += 1;
    setState({ status: "idle", message: null });
  }, []);

  const locate = useCallback(
    (onSuccess: (lat: number, lon: number) => void) => {
      if (state.status === "locating") {
        return;
      }
      const geo =
        typeof navigator !== "undefined" ? navigator.geolocation : undefined;
      if (!geo || typeof geo.getCurrentPosition !== "function") {
        setState({
          status: "unavailable",
          message: `Browser geolocation is unavailable. ${FALLBACK_HINT}`,
        });
        return;
      }

      const requestId = ++requestIdRef.current;
      setState({
        status: "locating",
        message: "Locating your position...",
      });

      geo.getCurrentPosition(
        (position) => {
          if (requestId !== requestIdRef.current) {
            return;
          }
          const lat = position?.coords?.latitude;
          const lon = position?.coords?.longitude;
          if (
            typeof lat !== "number" ||
            typeof lon !== "number" ||
            !Number.isFinite(lat) ||
            !Number.isFinite(lon) ||
            lat < -90 ||
            lat > 90 ||
            lon < -180 ||
            lon > 180
          ) {
            setState({
              status: "error",
              message: `Received invalid browser coordinates. ${FALLBACK_HINT}`,
            });
            return;
          }
          setState({
            status: "success",
            message: null,
          });
          onSuccess(lat, lon);
        },
        (err) => {
          if (requestId !== requestIdRef.current) {
            return;
          }
          const code = err?.code;
          if (code === 1) {
            setState({
              status: "denied",
              message: `Location permission was denied. ${FALLBACK_HINT}`,
            });
          } else if (code === 3) {
            setState({
              status: "timeout",
              message: `Location request timed out. ${FALLBACK_HINT}`,
            });
          } else {
            setState({
              status: "error",
              message: `Unable to determine your location. ${FALLBACK_HINT}`,
            });
          }
        },
        {
          enableHighAccuracy: false,
          timeout: GEOLOCATION_TIMEOUT_MS,
          maximumAge: 60_000,
        },
      );
    },
    [state.status],
  );

  return {
    geolocationState: state,
    locate,
    cancelGeolocation: cancel,
    clearGeolocationStatus: clearStatus,
  };
}
