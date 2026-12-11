import type { PlaceDetailPlaceholderProps } from "../../types";

/**
 * Typed placeholder owned by Johnson Zhang (`xinyz62`) for `feature/ui`.
 */
export function PlaceDetailPlaceholder({
  selectedPlaceId,
  detailState,
}: PlaceDetailPlaceholderProps) {
  return (
    <section
      className="sal-panel sal-panel--placeholder"
      aria-label="Place detail placeholder"
    >
      <h2>Place Detail Placeholder (Johnson&apos;s `feature/ui` Scope)</h2>
      {!selectedPlaceId ? (
        <p className="sal-muted">Select a place to inspect details.</p>
      ) : detailState.status === "loading" ? (
        <p className="sal-muted">Loading details for {selectedPlaceId}...</p>
      ) : detailState.status === "error" && detailState.error ? (
        <div className="sal-alert" role="alert">
          Detail error ({detailState.error.code}): {detailState.error.message}
        </div>
      ) : detailState.data ? (
        <div>
          <p>
            <strong>{detailState.data.place.name}</strong> (
            <code>{detailState.data.place.place_id}</code>)
          </p>
          <p className="sal-muted">
            Address: {detailState.data.place.address ?? "Unavailable"}
            {detailState.data.place.city ? `, ${detailState.data.place.city}` : ""}
            {detailState.data.place.zip_code ? ` ${detailState.data.place.zip_code}` : ""} ·
            Cuisine: {detailState.data.place.cuisine ?? "Unavailable"} · Price:{" "}
            {detailState.data.place.price !== null &&
            detailState.data.place.price !== undefined
              ? `$${detailState.data.place.price}`
              : "Unavailable"}
          </p>
          {detailState.data.place.opening_hours || detailState.data.place.website ? (
            <p className="sal-muted">
              {detailState.data.place.opening_hours
                ? `Hours: ${detailState.data.place.opening_hours}`
                : ""}
              {detailState.data.place.opening_hours && detailState.data.place.website
                ? " · "
                : ""}
              {detailState.data.place.website &&
              /^https?:\/\//i.test(detailState.data.place.website) ? (
                <a
                  href={detailState.data.place.website}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Website
                </a>
              ) : null}
            </p>
          ) : null}
          {detailState.data.missing_fields.length > 0 ? (
            <p className="sal-muted">
              Missing fields: {detailState.data.missing_fields.join(", ")}
            </p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
