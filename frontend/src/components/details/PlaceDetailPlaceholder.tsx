import type { PlaceDetailPlaceholderProps } from "../../types";

/** Place details panel displaying canonical metadata and missing-attribute pills. */
export function PlaceDetailPlaceholder({
  selectedPlaceId,
  detailState,
}: PlaceDetailPlaceholderProps) {
  const place = detailState.data?.place;
  const coordinates = place?.latitude != null && place.longitude != null
    ? `${place.latitude},${place.longitude}` : null;
  const destination = coordinates ?? (place?.address ? [place.address, place.city, "WA"].filter(Boolean).join(", ") : null);

  return (
    <section
      className="sal-panel sal-panel--placeholder"
      aria-label="Place detail placeholder"
    >
      <h2>Place Details</h2>
      {!selectedPlaceId ? (
        <p className="sal-muted">Select a place to inspect details.</p>
      ) : detailState.status === "loading" ? (
        <p className="sal-muted">Loading details for {selectedPlaceId}...</p>
      ) : detailState.status === "error" && detailState.error ? (
        <div className="sal-alert" role="alert">
          Detail error ({detailState.error.code}): {detailState.error.message}
        </div>
      ) : place ? (
        <div>
          <p>
            <strong>{place.name}</strong>{" "}
            <span className="sal-badge">{place.category}</span>
            <code>{place.place_id}</code>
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
          {destination ? (
            <p className="sal-actions">
              {coordinates ? (
                <a target="_blank" rel="noopener noreferrer"
                  href={`https://www.openstreetmap.org/?mlat=${place.latitude}&mlon=${place.longitude}#map=17/${place.latitude}/${place.longitude}`}>
                  View on OpenStreetMap
                </a>
              ) : null}
              <a target="_blank" rel="noopener noreferrer"
                href={`https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination)}`}>
                Directions
              </a>
            </p>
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
