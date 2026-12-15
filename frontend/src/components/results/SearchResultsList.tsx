import { useState } from "react";
import { displayAddress } from "../common/displayAddress";
import { PlaceIcon } from "../common/PlaceIdentity";
import {
  DISTANCE_CAVEAT,
  METERS_PER_KM,
  METERS_PER_MILE,
  type SearchResultsListProps,
} from "../../types";

type ResultSortKey = "default" | "name_asc" | "completeness";

function completenessScore(place: {
  address?: string | null;
  opening_hours?: string | null;
  website?: string | null;
  cuisine?: string | null;
  price?: number | null;
}): number {
  return [
    place.address,
    place.opening_hours,
    place.website,
    place.cuisine,
    place.price,
  ].filter((v) => v !== null && v !== undefined && v !== "").length;
}

function formatDistance(distanceMeters: number): string {
  const meters = Math.round(distanceMeters);
  const km = (distanceMeters / METERS_PER_KM).toFixed(2);
  const miles = (distanceMeters / METERS_PER_MILE).toFixed(2);
  return `${meters} m (${km} km · ${miles} mi)`;
}

/** Foundation search results list owned by David Xu (`dehuixu2002`). */
export function SearchResultsList({
  searchState,
  selectedPlaceId,
  onSelectPlace,
  onPageChange,
  onRetry,
}: SearchResultsListProps) {
  const [sort, setSort] = useState<ResultSortKey>("default");
  if (searchState.status === "loading" && !searchState.data) {
    return (
      <section className="sal-panel" aria-label="Search results">
        <h2>Places</h2>
        <p className="sal-muted">Loading places...</p>
      </section>
    );
  }

  if (searchState.status === "error" && searchState.error) {
    return (
      <section className="sal-panel" aria-label="Search results">
        <h2>Places</h2>
        <div className="sal-alert" role="alert">
          Search is temporarily unavailable.
          <button type="button" className="sal-btn" onClick={onRetry}>Try again</button>
        </div>
      </section>
    );
  }

  const result = searchState.data;
  if (!result) {
    return (
      <section className="sal-panel" aria-label="Search results">
        <h2>Places</h2>
        <p className="sal-muted">Run a search to inspect matching places.</p>
      </section>
    );
  }

  if (result.status === "invalid_origin" || result.status === "error") {
    return (
      <section className="sal-panel" aria-label="Search results">
        <h2>Places</h2>
        <div className="sal-alert" role="alert">
          {result.status === "invalid_origin" ? "Choose a different starting point." : "Search couldn’t be completed."}
        </div>
      </section>
    );
  }

  const allowSort = result.starts?.length !== 2 && result.places.length > 1;
  const rows = [...result.places];
  if (allowSort && sort === "name_asc") rows.sort((a, b) => a.name.localeCompare(b.name));
  if (allowSort && sort === "completeness") rows.sort((a, b) => completenessScore(b) - completenessScore(a));
  const offset = result.offset ?? 0;
  const limit = result.limit;
  const isLoading = searchState.status === "loading";
  const hasNextPage = limit != null && offset + limit < result.total_count;

  return (
    <section className="sal-panel" aria-label="Search results">
      <div className="sal-results-heading">
        <h2>Places ({result.total_count})</h2>
        {result.places.length > 0 && <span>{offset + 1}–{offset + result.places.length} shown</span>}
      </div>
      {allowSort && <label className="sal-page-sort">Sort this page
        <select aria-label="Sort results" value={sort} onChange={e => setSort(e.target.value as ResultSortKey)}>
          <option value="default">{result.origin ? "Nearest" : "Default"}</option>
          <option value="name_asc">Name (A–Z)</option>
          <option value="completeness">Most info</option>
        </select>
      </label>}
      {isLoading ? <p role="status">Refreshing search. Showing previous results.</p> : null}
      {result.starts?.length === 2 ? (
        <div className="sal-meeting-info">
          <strong>{result.starts[0]!.label} + {result.starts[1]!.label}</strong>
          <div>Ranked by the longer of the two straight-line distances, shortest first.</div>
        </div>
      ) : result.starts?.length === 1 ? (
        <p className="sal-muted">Nearest to {result.starts[0]!.label} · Straight-line distances</p>
      ) : result.places.some((place) => place.distance_m != null) ? (
        <p className="sal-muted">{result.distance_caveat || DISTANCE_CAVEAT}</p>
      ) : null}
      {result.places.length === 0 ? (
        <p className="sal-muted">
          {result.message || "No places found. Try another search or loosen your filters."}
        </p>
      ) : (
        <ul className="sal-list sal-scroll-list sal-place-list">
          {rows.map((place, index) => {
            const isSelected = place.place_id === selectedPlaceId;
            return (
              <li key={place.place_id}>
                <button
                  type="button"
                  className={
                    isSelected
                      ? "sal-result-item sal-result-item--selected"
                      : "sal-result-item"
                  }
                  aria-pressed={isSelected}
                  onClick={() => onSelectPlace(place.place_id)}
                >
                  <PlaceIcon category={place.collection ?? place.category} cuisine={place.cuisine} />
                  <span className="sal-place-copy">
                    <span className="sal-place-kicker">
                      {place.collection ?? (place.category === "cafe" ? "Café" : place.category)}
                      {place.price != null && (place.menu_sample
                        ? ` · Menu item $${place.price.toFixed(2)}`
                        : ` · ~$${place.price.toFixed(0)}`)}
                    </span>
                    <strong className="sal-place-name">{place.name}</strong>
                    {place.cuisine && <span className="sal-place-tags">
                      {place.cuisine.split(";").map(token => token.trim().replaceAll("_", " ")).filter(Boolean).join(" · ")}
                    </span>}
                    {(place.address || place.city) && <span className="sal-place-location">
                      <svg aria-hidden="true" width="14" height="16" viewBox="0 0 16 18" fill="none" stroke="currentColor" strokeWidth="1.5">
                        <path d="M14 7q0 4-6 10Q2 11 2 7a6 6 0 1 1 12 0Z"/><circle cx="8" cy="7" r="2"/>
                      </svg>
                      {displayAddress(place.address) || place.city}
                    </span>}
                    {place.secondDistance != null && place.distance_m != null && result.starts ? (
                      <span className="sal-meeting-distances">
                        {offset === 0 && index === 0 && <strong>Best meeting point</strong>}
                        <span>{result.starts[0]!.label} · {Math.round(place.distance_m)} m</span>
                        <span>{result.starts[1]!.label} · {Math.round(place.secondDistance)} m</span>
                      </span>
                    ) : place.distance_m != null && <span className="sal-place-distance">{formatDistance(place.distance_m)}</span>}
                  </span>
                  <span className="sal-place-arrow" aria-hidden="true">›</span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {limit != null && (offset > 0 || hasNextPage) ? (
        <nav className="sal-results-pages" aria-label="Search results pagination">
          <button type="button" disabled={isLoading || offset === 0}
            onClick={() => onPageChange(Math.max(0, offset - limit))}>
            Previous page
          </button>
          <button type="button" disabled={isLoading || !hasNextPage}
            onClick={() => onPageChange(offset + limit)}>
            Next page
          </button>
        </nav>
      ) : null}
    </section>
  );
}
