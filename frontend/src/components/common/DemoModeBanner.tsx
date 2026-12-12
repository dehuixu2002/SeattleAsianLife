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
  const loadedCount = sources.filter((item) => item.status === "loaded").length;
  const issueSources = sources
    .filter((item) => item.status !== "loaded")
    .map((item) => `${item.label} (${item.status})`);

  const statusText =
    dataStatusState.status === "loading"
      ? "Checking dataset status..."
      : dataStatusState.status === "error"
        ? `Status check failed (${dataStatusState.error?.message ?? "unknown error"})`
        : dataStatusState.data
          ? `${dataStatusState.data.status.toUpperCase()} (${loadedCount}/${sources.length} loaded): ${dataStatusState.data.caveat}`
          : "Dataset status not yet loaded.";

  return (
    <section
      className={bannerClass}
      role="status"
      aria-label="API data mode notice"
    >
      <div>
        <strong>
          {demo ? "Demo data (synthetic)" : isMock
            ? "Synthetic Mock Mode (VITE_USE_MOCK_API=true)"
            : "Live HTTP Mode"}
        </strong>{" "}
        <span>— {statusText}</span>
        {issueSources.length > 0 ? (
          <div className="sal-muted">
            Inactive/error datasets: {issueSources.join(", ")}
          </div>
        ) : null}
      </div>
      {dataStatusState.data ? (
        <details className="sal-source-status">
          <summary>Data sources and coverage</summary>
          <ul>
            {dataStatusState.data.sources.map((source) => (
              <li key={source.source_key}>
                <strong>{source.label}</strong> &middot; {source.status.replaceAll("_", " ")}
                {source.record_count != null ? ` (${source.record_count} records)` : ""}
                {source.last_updated ? ` | Snapshot: ${source.last_updated}` : ""}
                {source.retrieved_at ? ` | Retrieved: ${source.retrieved_at}` : ""}
                {source.license ? ` | License: ${source.license}` : ""}
                {source.attribution ? ` | ${source.attribution}` : ""}
                {source.note ? ` | ${source.note}` : ""}
              </li>
            ))}
          </ul>
        </details>
      ) : null}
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
