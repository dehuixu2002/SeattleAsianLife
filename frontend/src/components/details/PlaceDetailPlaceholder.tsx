import type { PlaceDetailPlaceholderProps } from "../../types";

export function PlaceDetailPlaceholder({
  selectedPlaceId,
  detailState,
  distanceMeters,
  hasStartingPoint,
}: PlaceDetailPlaceholderProps) {
  const place = detailState.data?.place;
  const coordinates = place?.latitude != null && place.longitude != null
    ? `${place.latitude},${place.longitude}` : null;
  const address = place?.address ? [place.address, place.city, place.zip_code].filter(Boolean).join(", ") : null;
  const destination = coordinates ?? address;
  const distance = distanceMeters == null ? null : distanceMeters < 1000
    ? `${Math.round(distanceMeters)} m` : `${(distanceMeters / 1000).toFixed(1)} km`;
  const tags = [place?.category, ...((place?.cuisine ?? "").split(";").filter(Boolean))]
    .join(" · ").replaceAll("_", " ");

  return (
    <section className="sal-panel" aria-label="Place details">
      {!selectedPlaceId ? (
        <p>Choose a place on the map.</p>
      ) : detailState.status === "loading" ? (
        <p role="status">Loading place details...</p>
      ) : detailState.status === "error" ? (
        <p className="sal-alert" role="alert">Could not load details. Select the place again to retry.</p>
      ) : place ? (
        <>
          <h2 className="sal-place-name">{place.name}</h2>
          {tags && <p className="sal-place-kind">{tags}</p>}
          <p>{address ?? "Address unavailable"}</p>
          {distance ? (
            <p><strong>{distance} from your starting point</strong> <small>(straight-line distance)</small></p>
          ) : !hasStartingPoint ? (
            <p className="sal-muted">Use my location or choose a starting point to see the distance.</p>
          ) : null}
          {place.opening_hours && <p>Hours: {place.opening_hours}</p>}
          {place.price != null && <p>Estimated price: ${place.price}</p>}
          <div className="sal-actions">
            {destination && (
              <a target="_blank" rel="noopener noreferrer"
                href={`https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination)}`}>
                Directions
              </a>
            )}
            {place.website && /^https?:\/\//i.test(place.website) && (
              <a href={place.website} target="_blank" rel="noopener noreferrer">Website</a>
            )}
          </div>
        </>
      ) : null}
    </section>
  );
}
