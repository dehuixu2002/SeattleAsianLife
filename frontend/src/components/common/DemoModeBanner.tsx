import type { DemoModeBannerProps } from "../../types";

/** Foundation component owned by David Xu (`dehuixu2002`). */
export function DemoModeBanner({
  apiMode,
  demo,
  dataStatusState,
  onRefreshStatus,
}: DemoModeBannerProps) {
  const isMock = apiMode === "mock" || demo;
  const bannerClass = isMock
    ? "sal-banner"
    : "sal-banner sal-banner--live";

  const sources = dataStatusState.data?.sources ?? [];
  const loaded = (key: string) => sources.some(s => s.source_key === key && s.status === "loaded");
  const bikeNote = sources.find(s => s.source_key === "seattle_bike")?.note;
  const rows = [
    ["Map", "OpenStreetMap contributors"],
    ["Places", loaded("places") && (sources.find(s => s.source_key === "places")?.attribution || "Local place dataset")],
    ["Food safety inspections", loaded("inspections") && "Public Health – Seattle & King County"],
    ["Public transit", [loaded("metro_gtfs") && "King County Metro", loaded("sound_transit_gtfs") && "Sound Transit"].filter(Boolean).join(", ")],
    ["Bike parking", [loaded("seattle_bike") && "City of Seattle", bikeNote?.includes("OpenStreetMap") && "OpenStreetMap contributors"].filter(Boolean).join(", ")],
    ["Car parking", [(loaded("seattle_offstreet") || loaded("seattle_street")) && "City of Seattle", loaded("osm_parking") && "OpenStreetMap contributors"].filter(Boolean).join(", ")],
  ];

  return (
    <section
      className={bannerClass}
      role="status"
      aria-label="API data mode notice"
    >
      {isMock && <strong>Demo data (synthetic)</strong>}
      {dataStatusState.status === "error" && <p>Data availability could not be checked.</p>}
      <details className="sal-source-status">
        <summary className="sal-btn sal-panel-toggle">Data sources</summary>
        <ul className="sal-sources-popover">
          {rows.filter(([label, provider]) => provider && (!isMock || label === "Map")).map(([label, provider]) => (
            <li key={String(label)}><strong>{label}</strong>: {provider}</li>
          ))}
        </ul>
      </details>
      {onRefreshStatus ? (
        <button
          type="button"
          className="sal-btn"
          onClick={onRefreshStatus}
        >
          Refresh Status
        </button>
      ) : null}
    </section>
  );
}
