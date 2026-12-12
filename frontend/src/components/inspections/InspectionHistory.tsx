import {
  INSPECTION_DISCLAIMER,
  type InspectionHistoryProps,
} from "../../types";

/** King County food inspection history panel with violation details and disclaimer. */
export function InspectionHistory({
  selectedPlaceId,
  inspectionState,
  onRetry,
}: InspectionHistoryProps) {
  const data = inspectionState.data;
  const events = data?.status === "available" && data.match_status === "confirmed"
    ? data.inspections : [];

  const badgeClass =
    data?.match_status === "confirmed" && data.status === "available"
      ? "sal-badge sal-badge--ok"
      : data?.match_status === "uncertain"
        ? "sal-badge sal-badge--warn"
        : "sal-badge";

  return (
    <section
      className="sal-panel"
      aria-label="Inspection history"
    >
      <h2>King County Food Inspections</h2>
      {!selectedPlaceId ? (
        <p className="sal-muted">
          Select a place to view King County inspection status.
        </p>
      ) : inspectionState.status === "loading" ? (
        <p className="sal-muted">Loading inspections for {selectedPlaceId}...</p>
      ) : inspectionState.status === "error" && inspectionState.error ? (
        <div className="sal-alert" role="alert">
          Inspection error ({inspectionState.error.code}):{" "}
          {inspectionState.error.message}
          <button type="button" className="sal-btn" onClick={onRetry}>Retry inspections</button>
        </div>
      ) : data ? (
        <div>
          <p className="sal-muted">
            <span className={badgeClass}>{data.match_status}</span>
            Status: <strong>{data.status}</strong> · Match:{" "}
            <strong>{data.match_status}</strong> · Events:{" "}
            {events.length}
          </p>
          {data.match_status === "uncertain" ? (
            <div className="sal-alert" role="status">
              Candidate match is uncertain and withheld from confirmed inspection display.
            </div>
          ) : null}
          {data.message ? <p className="sal-muted">{data.message}</p> : null}
          {events.length > 0 ? (
            <ul className="sal-list">
              {events.map((event) => (
                <li key={event.inspection_id} className="sal-event-card">
                  <div className="sal-muted">
                    <strong>{event.inspection_date}</strong> · {event.inspection_result}
                    {event.grade ? ` (Grade: ${event.grade})` : ""}
                    {event.inspection_score !== null && event.inspection_score !== undefined
                      ? ` · Score: ${event.inspection_score}`
                      : ""}
                    {` · Violations: ${event.violations.length}`}
                    {event.source ? ` · Source: ${event.source}` : ""}
                  </div>
                  {event.violations.length > 0 ? (
                    <ul className="sal-list">
                      {event.violations.map((v, idx) => (
                        <li key={`${event.inspection_id}-v-${idx}`} className="sal-muted">
                          {v.violation_type ? (
                            <span
                              className={
                                v.violation_type.toUpperCase() === "RED"
                                  ? "sal-badge sal-badge--error"
                                  : "sal-badge"
                              }
                            >
                              {v.violation_type}
                            </span>
                          ) : null}
                          {v.violation_description ?? "Violation note unavailable"}
                          {v.violation_points != null ? ` (${v.violation_points} pts)` : ""}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : null}
          <p className="sal-muted">{data.disclaimer || INSPECTION_DISCLAIMER}</p>
        </div>
      ) : null}
    </section>
  );
}
