import { displayAddress } from "../common/displayAddress";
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
      {!selectedPlaceId ? (
        <p className="sal-muted">Select a place to inspect details.</p>
      ) : detailState.status === "loading" ? (
        <p className="sal-muted">Loading place details…</p>
      ) : detailState.status === "error" && detailState.error ? (
        <div className="sal-alert" role="alert">
          We couldn’t load details for this place.
          <button type="button" className="sal-btn" onClick={onRetry}>Retry details</button>
        </div>
      ) : place ? (
        <div>
          <h2 className="sal-place-name">{place.name}</h2>
          <p className="sal-place-category">
            <span className="sal-badge">{place.category}</span>
            {place.cuisine ? ` · ${place.cuisine.replaceAll(";", ", ").replaceAll("_", " ")}` : ""}
          </p>
          <p className="sal-muted sal-place-address">
            {[displayAddress(place.address), place.city, place.zip_code].filter(Boolean).join(", ") || "Address unavailable"}
          </p>
          <p className="sal-muted">{place.price == null ? "Price not listed" : `Estimated $${place.price}`}</p>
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
            <a className="sal-btn sal-directions" href={directions} target="_blank"
              rel="noopener noreferrer">Get directions <span aria-hidden="true">↗</span></a>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
