import {
  INSPECTION_DISCLAIMER,
  type InspectionHistoryPlaceholderProps,
} from "../../types";

/**
 * Typed placeholder owned by Johnson Zhang (`xinyz62`) for `feature/ui`.
 */
export function InspectionHistoryPlaceholder({
  selectedPlaceId,
  inspectionState,
}: InspectionHistoryPlaceholderProps) {
  const data = inspectionState.data;

  return (
    <section
      className="sal-panel sal-panel--placeholder"
      aria-label="Inspection history placeholder"
    >
      <h2>Inspection History Placeholder (Johnson&apos;s `feature/ui` Scope)</h2>
      {!selectedPlaceId ? (
        <p className="sal-muted">
          Select a place to view King County inspection status.
        </p>
      ) : inspectionState.status === "loading" ? (
        <p className="sal-muted">Loading inspections for {selectedPlaceId}...</p>
      ) : inspectionState.status === "error" && detailOrError(inspectionState.error) ? (
        <div className="sal-alert" role="alert">
          Inspection error ({inspectionState.error.code}):{" "}
          {inspectionState.error.message}
        </div>
      ) : data ? (
        <div>
          <p className="sal-muted">
            Status: <strong>{data.status}</strong> · Match:{" "}
            <strong>{data.match_status}</strong> · Events:{" "}
            {data.inspections.length}
          </p>
          {data.message ? <p className="sal-muted">{data.message}</p> : null}
          <p className="sal-muted">{data.disclaimer || INSPECTION_DISCLAIMER}</p>
        </div>
      ) : null}
    </section>
  );
}

function detailOrError<T>(err: T | null): err is T {
  return err !== null;
}
