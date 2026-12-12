import { useEffect, useRef, useState } from "react";
import {
  PLACE_CATEGORIES,
  TRANSPORTATION_MODES,
  type OriginSource,
  type SearchFilterBarProps,
} from "../../types";

const RADIUS_DEBOUNCE_MS = 250;
const STRICT_NUMBER_RE = /^[+-]?(?:\d+\.?\d*|\.\d+)$/;

export const UW_ORIGIN_PRESETS = [
  { id: "uw-red-square", label: "UW Red Square", lat: 47.6559, lon: -122.3095 },
  { id: "uw-allen", label: "UW Paul G. Allen Center", lat: 47.6533, lon: -122.3059 },
  { id: "uw-odegaard", label: "UW Odegaard Library", lat: 47.6564, lon: -122.3104 },
  { id: "uw-hub", label: "UW HUB", lat: 47.6555, lon: -122.3051 },
] as const;

function selectedPresetId(
  lat?: number | null,
  lon?: number | null,
  originSource?: OriginSource,
): string {
  if (lat == null || lon == null) {
    return "";
  }
  if (originSource === "device") {
    return "device";
  }
  const match = UW_ORIGIN_PRESETS.find(
    (preset) => Math.abs(preset.lat - lat) < 1e-6 && Math.abs(preset.lon - lon) < 1e-6,
  );
  return match?.id ?? "custom";
}

type ParseOutcome =
  | { ok: true; value: number | null }
  | { ok: false; error: string };

function parseFiniteNonNegative(
  raw: string,
  { max = Infinity, errorMessage }: { max?: number; errorMessage: string },
): ParseOutcome {
  const trimmed = raw.trim();
  if (trimmed === "") {
    return { ok: true, value: null };
  }
  if (!STRICT_NUMBER_RE.test(trimmed)) {
    return { ok: false, error: errorMessage };
  }
  const numeric = Number(trimmed);
  if (!Number.isFinite(numeric) || numeric < 0 || numeric > max) {
    return { ok: false, error: errorMessage };
  }
  return { ok: true, value: numeric };
}

/** Foundation search & layer-toggle bar owned by David Xu (`dehuixu2002`). */
export function SearchFilterBar({
  params,
  accessibilityParams,
  isLoading,
  parkingVisibility,
  originSource = "none",
  geolocationState,
  onParamsChange,
  onAccessibilityParamsChange,
  onParkingVisibilityChange,
  onOriginChange,
  onLocateMe,
  onUseUwCampus,
  onSubmit,
  onReset,
}: SearchFilterBarProps) {
  const [priceText, setPriceText] = useState(() =>
    params.max_price != null && Number.isFinite(params.max_price)
      ? String(params.max_price)
      : "",
  );
  const [priceError, setPriceError] = useState<string | null>(null);

  const [searchRadiusText, setSearchRadiusText] = useState(() =>
    params.max_distance_m != null && Number.isFinite(params.max_distance_m)
      ? String(params.max_distance_m)
      : "",
  );
  const [searchRadiusError, setSearchRadiusError] = useState<string | null>(null);

  const [radiusText, setRadiusText] = useState(() =>
    accessibilityParams.radius_m != null &&
    Number.isFinite(accessibilityParams.radius_m)
      ? String(accessibilityParams.radius_m)
      : "",
  );
  const [radiusError, setRadiusError] = useState<string | null>(null);

  const radiusTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latestAccessParamsRef = useRef(accessibilityParams);
  latestAccessParamsRef.current = accessibilityParams;
  const latestPriceTextRef = useRef(priceText);
  latestPriceTextRef.current = priceText;
  const latestSearchRadiusTextRef = useRef(searchRadiusText);
  latestSearchRadiusTextRef.current = searchRadiusText;
  const latestRadiusTextRef = useRef(radiusText);
  latestRadiusTextRef.current = radiusText;

  const clearRadiusTimer = () => {
    if (radiusTimerRef.current !== null) {
      clearTimeout(radiusTimerRef.current);
      radiusTimerRef.current = null;
    }
  };

  useEffect(() => clearRadiusTimer, []);

  useEffect(() => {
    const parsed = parseFiniteNonNegative(latestPriceTextRef.current, { errorMessage: "" });
    if (parsed.ok && parsed.value === (params.max_price ?? null)) {
      return;
    }
    setPriceText(
      params.max_price != null && Number.isFinite(params.max_price)
        ? String(params.max_price)
        : "",
    );
    setPriceError(null);
  }, [params.max_price]);

  useEffect(() => {
    const parsed = parseFiniteNonNegative(latestSearchRadiusTextRef.current, {
      max: 50_000,
      errorMessage: "",
    });
    if (parsed.ok && parsed.value === (params.max_distance_m ?? null)) {
      return;
    }
    setSearchRadiusText(
      params.max_distance_m != null && Number.isFinite(params.max_distance_m)
        ? String(params.max_distance_m)
        : "",
    );
    setSearchRadiusError(null);
  }, [params.max_distance_m]);

  useEffect(() => {
    const parsed = parseFiniteNonNegative(latestRadiusTextRef.current, {
      max: 5000,
      errorMessage: "",
    });
    if (parsed.ok && parsed.value === (accessibilityParams.radius_m ?? null)) {
      return;
    }
    setRadiusText(
      accessibilityParams.radius_m != null && Number.isFinite(accessibilityParams.radius_m)
        ? String(accessibilityParams.radius_m)
        : "",
    );
    setRadiusError(null);
  }, [accessibilityParams.radius_m]);

  const handlePriceChange = (raw: string) => {
    setPriceText(raw);
    const parsed = parseFiniteNonNegative(raw, {
      errorMessage: "Enter a non-negative price.",
    });
    if (!parsed.ok) {
      setPriceError(parsed.error);
      return;
    }
    setPriceError(null);
    onParamsChange({
      ...params,
      max_price: parsed.value,
      offset: 0,
    });
  };

  const updateOrigin = (
    nextParams: typeof params,
    nextSource: OriginSource,
  ) => {
    if (onOriginChange) {
      onOriginChange(nextParams, nextSource);
    } else {
      onParamsChange(nextParams);
    }
  };

  const handleOriginPresetChange = (presetId: string) => {
    const preset = UW_ORIGIN_PRESETS.find((item) => item.id === presetId);
    if (!preset) {
      setSearchRadiusText("");
      setSearchRadiusError(null);
      updateOrigin(
        {
          ...params,
          origin_lat: null,
          origin_lon: null,
          max_distance_m: null,
          offset: 0,
        },
        "none",
      );
      return;
    }
    updateOrigin(
      {
        ...params,
        origin_lat: preset.lat,
        origin_lon: preset.lon,
        offset: 0,
      },
      "preset",
    );
  };

  const handleSearchRadiusChange = (raw: string) => {
    setSearchRadiusText(raw);
    const parsed = parseFiniteNonNegative(raw, {
      max: 50_000,
      errorMessage: "Enter a search radius from 0 to 50000 m.",
    });
    if (!parsed.ok) {
      setSearchRadiusError(parsed.error);
      return;
    }
    setSearchRadiusError(null);
    onParamsChange({
      ...params,
      max_distance_m: parsed.value,
      offset: 0,
    });
  };

  const handleRadiusChange = (raw: string) => {
    setRadiusText(raw);
    clearRadiusTimer();
    const parsed = parseFiniteNonNegative(raw, {
      max: 5000,
      errorMessage: "Enter a radius from 0 to 5000 m.",
    });
    if (!parsed.ok) {
      setRadiusError(parsed.error);
      return;
    }
    setRadiusError(null);
    const nextRadius = parsed.value === null ? undefined : parsed.value;
    radiusTimerRef.current = setTimeout(() => {
      radiusTimerRef.current = null;
      const current = latestAccessParamsRef.current;
      if (current.radius_m !== nextRadius) {
        onAccessibilityParamsChange({
          ...current,
          radius_m: nextRadius,
        });
      }
    }, RADIUS_DEBOUNCE_MS);
  };

  const handleFormReset = () => {
    clearRadiusTimer();
    setPriceText("");
    setPriceError(null);
    setSearchRadiusText("");
    setSearchRadiusError(null);
    setRadiusText("");
    setRadiusError(null);
    onReset();
  };

  return (
    <form
      className="sal-search-bar"
      aria-label="Place search filters"
      onSubmit={(event) => {
        event.preventDefault();
        if (priceError || searchRadiusError) {
          return;
        }
        if (radiusTimerRef.current !== null && !radiusError) {
          const parsed = parseFiniteNonNegative(radiusText, {
            max: 5000,
            errorMessage: "Enter a radius from 0 to 5000 m.",
          });
          clearRadiusTimer();
          if (parsed.ok) {
            const nextRadius = parsed.value === null ? undefined : parsed.value;
            if (accessibilityParams.radius_m !== nextRadius) {
              onAccessibilityParamsChange({
                ...accessibilityParams,
                radius_m: nextRadius,
              });
            }
          }
        }
        onSubmit();
      }}
    >
      <div className="sal-search-grid">
        <label className="sal-field">
          <span>Search keyword</span>
          <input
            type="search"
            name="keyword"
            placeholder="Name, address, cuisine or category"
            value={params.keyword ?? ""}
            onChange={(event) =>
              onParamsChange({ ...params, keyword: event.target.value, offset: 0 })
            }
          />
        </label>

        <label className="sal-field">
          <span>Category</span>
          <select
            name="category"
            value={params.category ?? ""}
            onChange={(event) =>
              onParamsChange({
                ...params,
                category: event.target.value as typeof params.category,
                offset: 0,
              })
            }
          >
            <option value="">All categories</option>
            {PLACE_CATEGORIES.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
        </label>

        <label className="sal-field">
          <span>Cuisine token</span>
          <input
            type="text"
            name="cuisine"
            placeholder="e.g. noodles or bakery"
            value={params.cuisine ?? ""}
            onChange={(event) =>
              onParamsChange({ ...params, cuisine: event.target.value, offset: 0 })
            }
          />
        </label>

        <label className="sal-field">
          <span>Max price ($)</span>
          <input
            type="text"
            inputMode="decimal"
            name="max_price"
            placeholder="Any"
            aria-invalid={priceError !== null}
            value={priceText}
            onChange={(event) => handlePriceChange(event.target.value)}
          />
          {priceError ? (
            <span className="sal-field-error" role="status">
              {priceError}
            </span>
          ) : null}
        </label>

        <label className="sal-field">
          <span>Travel mode</span>
          <select
            name="mode"
            value={accessibilityParams.mode ?? ""}
            onChange={(event) =>
              onAccessibilityParamsChange({
                ...accessibilityParams,
                mode: event.target.value as typeof accessibilityParams.mode,
              })
            }
          >
            <option value="">All modes</option>
            {TRANSPORTATION_MODES.map((mode) => (
              <option key={mode} value={mode}>
                {mode}
              </option>
            ))}
          </select>
        </label>

        <div className="sal-field">
          <label htmlFor="sal-origin-select">
            <span>Starting origin</span>
          </label>
          <select
            id="sal-origin-select"
            name="origin_preset"
            value={selectedPresetId(params.origin_lat, params.origin_lon, originSource)}
            onChange={(event) => handleOriginPresetChange(event.target.value)}
          >
            <option value="">All Seattle (no origin)</option>
            {UW_ORIGIN_PRESETS.map((preset) => (
              <option key={preset.id} value={preset.id}>
                {preset.label}
              </option>
            ))}
            {params.origin_lat != null &&
            params.origin_lon != null &&
            selectedPresetId(params.origin_lat, params.origin_lon, originSource) === "device" ? (
              <option value="device">
                My location ({params.origin_lat.toFixed(4)}, {params.origin_lon.toFixed(4)})
              </option>
            ) : null}
            {params.origin_lat != null &&
            params.origin_lon != null &&
            selectedPresetId(params.origin_lat, params.origin_lon, originSource) === "custom" ? (
              <option value="custom">
                Map point ({params.origin_lat.toFixed(4)}, {params.origin_lon.toFixed(4)})
              </option>
            ) : null}
          </select>
          <div className="sal-actions" style={{ marginTop: "0.25rem" }}>
            {onLocateMe ? (
              <button
                type="button"
                className="sal-btn"
                disabled={geolocationState?.status === "locating"}
                title="Locate your browser position (or use UW Campus / pick on map)"
                onClick={onLocateMe}
              >
                {geolocationState?.status === "locating" ? "Locating..." : "Locate me"}
              </button>
            ) : null}
            {onUseUwCampus ? (
              <button
                type="button"
                className="sal-btn"
                onClick={onUseUwCampus}
              >
                Use UW campus
              </button>
            ) : null}
          </div>
          {geolocationState?.message ? (
            <span
              className={
                geolocationState.status === "locating" ? "sal-muted" : "sal-field-error"
              }
              role={geolocationState.status === "locating" ? "status" : "alert"}
            >
              {geolocationState.message}
            </span>
          ) : null}
        </div>

        <label className="sal-field">
          <span>Search radius (m)</span>
          <input
            type="text"
            inputMode="decimal"
            name="max_distance_m"
            placeholder="Any"
            disabled={params.origin_lat == null || params.origin_lon == null}
            aria-invalid={searchRadiusError !== null}
            value={searchRadiusText}
            onChange={(event) => handleSearchRadiusChange(event.target.value)}
          />
          {searchRadiusError ? (
            <span className="sal-field-error" role="status">
              {searchRadiusError}
            </span>
          ) : null}
        </label>

        <label className="sal-field">
          <span>Accessibility radius (m)</span>
          <input
            type="text"
            inputMode="decimal"
            name="radius_m"
            placeholder="500"
            aria-invalid={radiusError !== null}
            value={radiusText}
            onChange={(event) => handleRadiusChange(event.target.value)}
          />
          {radiusError ? (
            <span className="sal-field-error" role="status">
              {radiusError} The previous radius is still active.
            </span>
          ) : null}
        </label>

        <div className="sal-actions">
          <button
            type="submit"
            className="sal-btn sal-btn--primary"
            disabled={
              isLoading ||
              priceError !== null ||
              searchRadiusError !== null
            }
          >
            {isLoading ? "Searching..." : "Search"}
          </button>
          <button type="button" className="sal-btn" onClick={handleFormReset}>
            Reset
          </button>
        </div>
      </div>

      <div className="sal-toggles" aria-label="Shared mobility layer visibility">
        <label>
          <input
            type="checkbox"
            checked={parkingVisibility.showTransitAndBike}
            onChange={(event) =>
              onParkingVisibilityChange({
                ...parkingVisibility,
                showTransitAndBike: event.target.checked,
              })
            }
          />{" "}
          Transit &amp; Bike
        </label>
        <label>
          <input
            type="checkbox"
            checked={parkingVisibility.showPublicPermissive}
            onChange={(event) =>
              onParkingVisibilityChange({
                ...parkingVisibility,
                showPublicPermissive: event.target.checked,
              })
            }
          />{" "}
          Public &amp; Permissive Parking
        </label>
        <label>
          <input
            type="checkbox"
            checked={parkingVisibility.showRestrictedCustomer}
            onChange={(event) =>
              onParkingVisibilityChange({
                ...parkingVisibility,
                showRestrictedCustomer: event.target.checked,
              })
            }
          />{" "}
          Customer / Permit Parking
        </label>
        <label>
          <input
            type="checkbox"
            checked={parkingVisibility.showUnverified}
            onChange={(event) =>
              onParkingVisibilityChange({
                ...parkingVisibility,
                showUnverified: event.target.checked,
              })
            }
          />{" "}
          Unverified SDOT/OSM (Verify signage)
        </label>
      </div>
    </form>
  );
}
