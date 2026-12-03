import type { DemoModeBannerProps } from "../../types";

/** Foundation component owned by David Xu (`dehuixu2002`). */
export function DemoModeBanner({
  apiMode,
  dataStatusState,
  onRefreshStatus,
}: DemoModeBannerProps) {
  const isMock = apiMode === "mock";
  const bannerClass = isMock
    ? "sal-banner"
    : "sal-banner sal-banner--live";

  const statusText =
    dataStatusState.status === "loading"
      ? "Checking dataset status..."
      : dataStatusState.status === "error"
        ? `Status check failed (${dataStatusState.error?.message ?? "unknown error"})`
        : dataStatusState.data
          ? `${dataStatusState.data.status.toUpperCase()}: ${dataStatusState.data.caveat}`
          : "Dataset status not yet loaded.";

  return (
    <section
      className={bannerClass}
      role="status"
      aria-label="API data mode notice"
    >
      <div>
        <strong>
          {isMock
            ? "Synthetic Mock Mode (VITE_USE_MOCK_API=true)"
            : "Live FastAPI Mode"}
        </strong>{" "}
        <span>— {statusText}</span>
      </div>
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
