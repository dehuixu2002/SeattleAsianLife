import {
  DISTANCE_CAVEAT,
  METERS_PER_KM,
  METERS_PER_MILE,
  type SearchResultsListProps,
} from "../../types";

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
}: SearchResultsListProps) {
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
          <strong>Search failed ({searchState.error.code}):</strong>{" "}
          {searchState.error.message}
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
          {result.message ?? (result.status === "invalid_origin" ? "Origin coordinates are invalid." : "Search failed.")}
        </div>
      </section>
    );
  }

  const offset = result.offset ?? 0;
  const limit = result.limit;
  const isLoading = searchState.status === "loading";
  const hasNextPage = limit != null && offset + limit < result.total_count;

  return (
    <section className="sal-panel" aria-label="Search results">
      <h2>Places ({result.total_count})</h2>
      {isLoading ? <p role="status">Refreshing search. Showing previous results.</p> : null}
      {result.places.some((place) => place.distance_m != null) ? (
        <p className="sal-muted">{result.distance_caveat || DISTANCE_CAVEAT}</p>
      ) : null}
      {result.places.length === 0 ? (
        <p className="sal-muted">
          {result.message ?? "No places matched your filters."}
        </p>
      ) : (
        <ul className="sal-list sal-scroll-list">
          {result.places.map((place) => {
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
                  <div>
                    <strong>{place.name}</strong>
                  </div>
                  <div className="sal-muted">
                    <span className="sal-badge">{place.category}</span>
                    {place.cuisine ? (
                      <span>{place.cuisine}</span>
                    ) : (
                      <span>No cuisine tag</span>
                    )}
                    {" · "}
                    <span>
                      {place.price !== null && place.price !== undefined
                        ? `$${place.price.toFixed(0)} est.`
                        : "Price unavailable"}
                    </span>
                  </div>
                  <div className="sal-muted">
                    {place.address ?? place.city ?? "Address unavailable"}
                    {place.distance_m !== null && place.distance_m !== undefined
                      ? ` · ${formatDistance(place.distance_m)}`
                      : ""}
                    {place.latitude === null ||
                    place.latitude === undefined ||
                    place.longitude === null ||
                    place.longitude === undefined
                      ? " · Missing coordinates"
                      : ""}
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {limit != null && (offset > 0 || hasNextPage) ? (
        <nav aria-label="Search results pagination">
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
