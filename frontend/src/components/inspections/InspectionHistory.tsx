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

  return (
    <section
      className="sal-panel"
      aria-label="Inspection history"
    >
      {!selectedPlaceId ? (
        <p className="sal-muted">
          Select a place to view King County inspection status.
        </p>
      ) : inspectionState.status === "loading" ? (
        <p className="sal-muted">Looking up inspections…</p>
      ) : inspectionState.status === "error" && inspectionState.error ? (
        <div className="sal-alert" role="alert">
          Inspection records are temporarily unavailable.
          <button type="button" className="sal-btn" onClick={onRetry}>Retry inspections</button>
        </div>
      ) : data ? (
        <div>
          {events.length === 0 ? (
            <p className="sal-muted">
              {data.match_status === "uncertain"
                ? "We couldn’t verify that the available inspection records belong to this place."
                : data.status === "error"
                  ? "Inspection records are temporarily unavailable."
                  : "No confirmed inspection records are available for this place."}
            </p>
          ) : <p className="sal-muted">{events.length} {events.length === 1 ? "visit" : "visits"} · {data.source}</p>}
          {events[0] && (
            <p className="sal-muted">
              County record for <strong>{events[0].business_name}</strong> · {events[0].establishment_id}
            </p>
          )}
          {events.length > 0 ? (
            <ul className="sal-list">
              {events.map((event) => (
                <li key={event.inspection_id} className="sal-event-card">
                  <div className="sal-muted">
                    <strong>{event.inspection_date}</strong> <span>{event.inspection_result}</span><br />
                    {event.grade ? `Grade: ${event.grade} · ` : ""}
                    {event.inspection_score !== null && event.inspection_score !== undefined
                      ? `Score: ${event.inspection_score} · `
                      : ""}
                    {event.violations.length ? `Violations: ${event.violations.length}` : "The source lists no violation details."}
                    {event.source && event.source !== data.source ? ` · Source: ${event.source}` : ""}
                  </div>
                  {event.inspection_closed_business?.trim().toLowerCase() === "yes" ? (
                    <p className="sal-badge sal-badge--error">Closed at this inspection</p>
                  ) : null}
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
          <p className="sal-history-note">{data.disclaimer || INSPECTION_DISCLAIMER}</p>
        </div>
      ) : null}
    </section>
  );
}
