import { useState } from "react";
import { PlaceIcon } from "../common/PlaceIdentity";
import { OpeningHours } from "./OpeningHours";
import { GuideIcon } from "../common/GuideIcon";
import { displayAddress } from "../common/displayAddress";
import type { PlaceDetailProps } from "../../types";

/** Place details panel displaying visitor information. */
export function PlaceDetail({
  saved, onSave, selectedPlaceId,
  detailState,
  onRetry,
}: PlaceDetailProps) {
  const [copyStatus, setCopyStatus] = useState("");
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
          <div className="sal-place-actions">
            <button type="button" className="sal-btn" onClick={onRetry}>Retry details</button>
            {saved && onSave && selectedPlaceId && (
              <button type="button" className="sal-btn" onClick={() =>
                onSave({ place_id: selectedPlaceId, name: selectedPlaceId, category: "restaurant" })}>
                Remove from saved
              </button>
            )}
          </div>
        </div>
      ) : place ? (
        <div className="sal-venue">
          <div className="sal-venue-title">
            <PlaceIcon category={place.collection ?? place.category} cuisine={place.cuisine} />
            <div>
              <span className="sal-place-kicker">{place.collection ?? (place.category === "cafe" ? "Café" : place.category)}</span>
              <h2 className="sal-place-name">{place.name}</h2>
            </div>
          </div>
          <div className="sal-place-actions">
            {onSave && <button type="button" aria-pressed={saved} onClick={() =>
              onSave({ place_id: place.place_id, name: place.name, category: place.category })}>
              {saved ? "♥ Saved" : "♡ Save"}
            </button>}
            {place.address && <button type="button" onClick={async () => {
              try {
                await navigator.clipboard.writeText([place.address, place.city, place.zip_code]
                  .filter(Boolean).join(", "));
                setCopyStatus("Address copied");
              } catch {
                setCopyStatus("Copy unavailable. Select the address below.");
              }
            }}>Copy address</button>}
            {destination && <a href={`https://maps.apple.com/?daddr=${encodeURIComponent(destination)}`}
              target="_blank" rel="noopener noreferrer">Apple Maps ↗</a>}
            {destination && <a href={`https://www.google.com/maps/dir/?${new URLSearchParams({ api: "1", destination })}`}
              target="_blank" rel="noopener noreferrer">Google Maps ↗</a>}
          </div>
          {copyStatus && <span role="status">{copyStatus}</span>}
          {place.cuisine && <div className="sal-venue-tags">
            {place.cuisine.split(";").filter(token => token.trim()).map((token, i) =>
              <span key={i}>{token.trim().replaceAll("_", " ")}</span>)}
          </div>}
          <div className="sal-info-line">
            <GuideIcon name="pin" />
            <div className="sal-place-address">
              <strong>{displayAddress(place.address) || "Street address unavailable"}</strong>
              <div>{[place.city, place.zip_code].filter(Boolean).join(" ")}</div>
            </div>
          </div>
          {place.opening_hours && <OpeningHours value={place.opening_hours} />}
          {place.price != null && (place.menu_sample ? (
            <div className="sal-info-line">
              <GuideIcon name="menu" />
              <div>
                <strong>{place.menu_sample.item} · ${place.price.toFixed(2)}</strong>
                <div className="sal-muted">
                  <a href={place.menu_sample.reference_url} target="_blank" rel="noopener noreferrer">
                    Menu
                  </a> · Checked {place.menu_sample.verified_at}
                </div>
                <div className="sal-muted">One item. Tax, tips and extras may vary.</div>
              </div>
            </div>
          ) : <div className="sal-muted">Estimated ${place.price}</div>)}
          <div className="sal-venue-links">
            {directions && <a className="sal-btn sal-directions" href={directions} target="_blank"
              rel="noopener noreferrer">Get directions <span aria-hidden="true">↗</span></a>}
            {place.website && /^https?:\/\//i.test(place.website) &&
              <a className="sal-btn" href={place.website} target="_blank" rel="noopener noreferrer">
                Website <span aria-hidden="true">↗</span>
              </a>}
          </div>
        </div>
      ) : null}
    </section>
  );
}
