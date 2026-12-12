import type { PlaceDetailProps } from "../../types";

/** Place details panel displaying canonical metadata and missing-attribute pills. */
export function PlaceDetail({
  selectedPlaceId,
  detailState,
  onRetry,
}: PlaceDetailProps) {
  const detail = detailState.data;
  const place = detail?.place;
  const hasCoordinates = place?.latitude != null && place.longitude != null;
  const destination = hasCoordinates ? `${place.latitude},${place.longitude}`
    : place?.address?.trim() ? [place.address, place.city, place.zip_code].filter(Boolean).join(", ")
    : "";
  const directions = /^https?:\/\//i.test(detail?.directions_url ?? "")
    ? detail?.directions_url
    : destination ? `https://www.google.com/maps/dir/?${new URLSearchParams({ api: "1", destination })}`
    : null;

  return (
    <section
      className="sal-panel"
      aria-label="Place detail"
    >
      <h2>Place Details</h2>
      {!selectedPlaceId ? (
        <p className="sal-muted">Select a place to inspect details.</p>
      ) : detailState.status === "loading" ? (
        <p className="sal-muted">Loading details for {selectedPlaceId}...</p>
      ) : detailState.status === "error" && detailState.error ? (
        <div className="sal-alert" role="alert">
          Detail error ({detailState.error.code}): {detailState.error.message}
          <button type="button" className="sal-btn" onClick={onRetry}>Retry details</button>
        </div>
      ) : place ? (
        <div>
          <p>
            <strong>{place.name}</strong>{" "}
            <span className="sal-badge">{place.category}</span>
          </p>
          <p className="sal-muted">
            Address: {place.address ?? "Unavailable"}
            {place.city ? `, ${place.city}` : ""}
            {place.zip_code ? ` ${place.zip_code}` : ""} · Cuisine:{" "}
            {place.cuisine ?? "Unavailable"} · Price:{" "}
            {place.price !== null && place.price !== undefined
              ? `$${place.price}`
              : "Unavailable"}
          </p>
          {place.latitude != null && place.longitude != null ? (
            <p className="sal-muted">
              Coordinates: {place.latitude.toFixed(5)}, {place.longitude.toFixed(5)} · Source:{" "}
              {place.source}
            </p>
          ) : (
            <p className="sal-muted">Coordinates unavailable · Source: {place.source}</p>
          )}
          {place.opening_hours || place.website ? (
            <p className="sal-muted">
              {place.opening_hours ? `Hours: ${place.opening_hours}` : ""}
              {place.opening_hours && place.website ? " · " : ""}
              {place.website && /^https?:\/\//i.test(place.website) ? (
                <a href={place.website} target="_blank" rel="noopener noreferrer">
                  Website
                </a>
              ) : null}
            </p>
          ) : null}
          {directions ? (
            <a href={directions} target="_blank" rel="noopener noreferrer">Get directions</a>
          ) : null}
          {detailState.data && detailState.data.missing_fields.length > 0 ? (
            <p className="sal-muted">
              Missing fields: {detailState.data.missing_fields.join(", ")}
            </p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
