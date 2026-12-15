import { useEffect, useRef, useState } from "react";
import {
  PLACE_CATEGORIES,
  TRANSPORTATION_MODES,
  type RequiredFacility,
  type SearchFilterBarProps,
} from "../../types";

const RADIUS_DEBOUNCE_MS = 250;
const STRICT_NUMBER_RE = /^[+-]?(?:\d+\.?\d*|\.\d+)$/;

export const UW_ORIGIN_PRESETS = [
  { id: "uw-red-square", label: "UW Red Square", lat: 47.6559, lon: -122.3095 },
  { id: "uw-allen", label: "UW Paul G. Allen Center", lat: 47.6533, lon: -122.3059 },
  { id: "uw-odegaard", label: "UW Odegaard Library", lat: 47.6564, lon: -122.3104 },
  { id: "uw-hub", label: "UW HUB", lat: 47.6555, lon: -122.3051 },
  // Sound Transit GTFS station N07, used as the U District reference point.
  { id: "u-district", label: "U District Station", lat: 47.660301, lon: -122.314132 },
  { id: "capitol-hill", label: "Capitol Hill Station", lat: 47.6196, lon: -122.3204 },
  { id: "chinatown-id", label: "Chinatown / International District", lat: 47.5984, lon: -122.3279 },
] as const;

function selectedPresetId(lat?: number | null, lon?: number | null): string {
  if (lat == null || lon == null) {
    return "";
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

export function SearchFilterBar({
  useSamplePrices = true,
  params,
  accessibilityParams,
  isLoading,
  onParamsChange,
  onAccessibilityParamsChange,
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

  const handleOriginPresetChange = (presetId: string) => {
    const preset = UW_ORIGIN_PRESETS.find((item) => item.id === presetId);
    if (!preset) {
      setSearchRadiusText("");
      setSearchRadiusError(null);
      onParamsChange({
        ...params,
        starts: undefined,
        origin_lat: null,
        origin_lon: null,
        max_distance_m: null,
        offset: 0,
      });
      return;
    }
    onParamsChange({
      ...params,
      starts: params.starts?.[1] && params.starts[1].label !== preset.label
        ? [preset, params.starts[1]] : undefined,
      origin_lat: preset.lat,
      origin_lon: preset.lon,
      offset: 0,
    });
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
    if (params.required_facility) {
      onParamsChange({ ...params, facility_radius_m: nextRadius ?? 500, offset: 0 });
    }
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
      <div className="sal-quick-search">
        <label className="sal-field">
          <span className="sal-visually-hidden">Search places</span>
          <input
            type="search"
            name="keyword"
            placeholder="Try sushi or noodles"
            value={params.keyword ?? ""}
            onChange={(event) =>
              onParamsChange({ ...params, keyword: event.target.value, offset: 0 })
            }
          />
        </label>
        <button type="submit" className="sal-btn sal-btn--primary"
          disabled={isLoading || priceError !== null || searchRadiusError !== null}>
          {isLoading ? "Searching…" : "Search"}
        </button>
      </div>

      {!useSamplePrices && <label className="sal-field">
        <span className="sal-visually-hidden">Explore a collection</span>
        <select aria-label="Explore a collection" value={params.collection ?? ""}
          onChange={(event) => {
            const next = { ...params, collection: event.target.value || undefined,
              category: "" as const, cuisine: "", keyword: "", offset: 0 };
            onParamsChange(next);
            onSubmit(next);
          }}>
          <option value="">Explore all collections</option>
          <optgroup label="Shops &amp; markets">
            <option value="market">Groceries &amp; fresh markets</option>
            <option value="books">Bookstores</option>
            <option value="stationery">Stationery</option>
            <option value="homeware">Home goods</option>
          </optgroup>
          <optgroup label="Culture &amp; community">
            <option value="museum">Museums</option>
            <option value="garden">Gardens</option>
            <option value="community">Community centers</option>
          </optgroup>
          <optgroup label="Sweet stops">
            <option value="tea">Bubble tea &amp; matcha</option>
            <option value="dessert">Desserts</option>
            <option value="bakery">Bakeries</option>
          </optgroup>
        </select>
      </label>}
      <details className="sal-disclosure">
        <summary>More filters{params.category || params.cuisine || params.max_price != null ||
          params.origin_lat != null || params.max_distance_m != null || params.open_now ||
          params.required_facility ? " · options set" : ""}</summary>
      <div className="sal-search-grid">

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
          <span>Cuisine</span>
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
          <span>{useSamplePrices ? "Max price ($)" : "Max menu item price ($)"}</span>
          <input
            type="text"
            inputMode="decimal"
            name="max_price"
            placeholder="Any"
            aria-describedby="sal-price-coverage"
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
        <p id="sal-price-coverage" className="sal-search-note">
          {useSamplePrices ? "A budget excludes places without a listed price."
            : "Only places with a dated menu example qualify. Other dishes, tax and tips may cost more."}
        </p>

        <label className="sal-field">
          <span>How you’ll get there</span>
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

        <label className="sal-field">
          <span>Starting point</span>
          <select
            name="origin_preset"
            value={selectedPresetId(params.origin_lat, params.origin_lon)}
            onChange={(event) => handleOriginPresetChange(event.target.value)}
          >
            <option value="">Anywhere in Seattle</option>
            {UW_ORIGIN_PRESETS.map((preset) => (
              <option key={preset.id} value={preset.id}>
                {preset.label}
              </option>
            ))}
            {params.origin_lat != null &&
            params.origin_lon != null &&
            selectedPresetId(params.origin_lat, params.origin_lon) === "custom" ? (
              <option value="custom">
                Custom starting point
              </option>
            ) : null}
          </select>
        </label>

        {params.origin_lat != null && params.origin_lon != null && (
          <label className="sal-field">
            <span>Second starting point</span>
            <select value={params.starts?.[1]?.label ?? ""} onChange={event => {
              const second = UW_ORIGIN_PRESETS.find(item => item.label === event.target.value);
              const first = UW_ORIGIN_PRESETS.find(item =>
                item.id === selectedPresetId(params.origin_lat, params.origin_lon)) ??
                { label: "Custom starting point", lat: params.origin_lat!, lon: params.origin_lon! };
              onParamsChange({ ...params, starts: second ? [first, second] : undefined, offset: 0 });
            }}>
              <option value="">Just me</option>
              {UW_ORIGIN_PRESETS.filter(item => item.id !== selectedPresetId(params.origin_lat, params.origin_lon))
                .map(item => <option key={item.id}>{item.label}</option>)}
            </select>
          </label>
        )}
        <label className="sal-field">
          <span>{params.starts?.length === 2 ? "Maximum distance for each (m)" : "Distance from start (m)"}</span>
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
          <span>Look for stops and parking within (m)</span>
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

        <label className="sal-field">
          <span>Require nearby verified facility</span>
          <select
            name="required_facility"
            value={params.required_facility ?? ""}
            onChange={(event) => {
              const value = (event.target.value || null) as RequiredFacility | null;
              const radius = parseFiniteNonNegative(radiusText, { max: 5000, errorMessage: "" });
              onParamsChange({
                ...params,
                required_facility: value,
                additional_facilities: undefined,
                free_parking: false,
                include_restricted_parking: false,
                facility_radius_m: value ? (radius.ok ? radius.value ?? 500 : accessibilityParams.radius_m ?? 500) : null,
                offset: 0,
              });
            }}
          >
            <option value="">Any</option>
            <option value="verified_parking">Verified car parking</option>
            <option value="bicycle_parking">Bicycle racks</option>
            <option value="transit">Transit stops</option>
          </select>
        </label>

        {params.required_facility === "verified_parking" && <>
          <label className="sal-checkbox-field">
            <input type="checkbox" checked={!!params.free_parking}
              onChange={e => onParamsChange({ ...params, free_parking: e.target.checked, offset: 0 })} />
            Listed as free without validation
          </label>
          <label className="sal-checkbox-field">
            <input type="checkbox" checked={!!params.include_restricted_parking}
              onChange={e => onParamsChange({ ...params, include_restricted_parking: e.target.checked, offset: 0 })} />
            Include customer and permit parking
          </label>
        </>}
        {params.additional_facilities?.map(kind => (
          <label key={kind} className="sal-checkbox-field">
            <input type="checkbox" checked onChange={() => onParamsChange({
              ...params, additional_facilities: params.additional_facilities?.filter(item => item !== kind),
              offset: 0,
            })} />
            Also require {kind === "transit" ? "transit stops" : "bicycle racks"}
          </label>
        ))}
        <label className="sal-checkbox-field">
          <input
            type="checkbox"
            name="open_now"
            checked={!!params.open_now}
            onChange={(event) =>
              onParamsChange({ ...params, open_now: event.target.checked || undefined, offset: 0 })
            }
          />
          <span>Open now only (Seattle time)</span>
        </label>

        <div className="sal-actions">
          <button type="button" className="sal-btn" onClick={handleFormReset}>
            Clear filters
          </button>
        </div>
      </div>
      </details>
    </form>
  );
}
