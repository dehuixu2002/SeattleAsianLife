import type { SearchResultsListProps } from "../../types";

/** Foundation search results list owned by David Xu (`dehuixu2002`). */
export function SearchResultsList({
  searchState,
  selectedPlaceId,
  onSelectPlace,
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

  if (result.status === "invalid_origin") {
    return (
      <section className="sal-panel" aria-label="Search results">
        <h2>Places</h2>
        <div className="sal-alert" role="alert">
          {result.message ?? "Origin coordinates are invalid."}
        </div>
      </section>
    );
  }

  return (
    <section className="sal-panel" aria-label="Search results">
      <h2>Places ({result.total_count})</h2>
      {result.places.length === 0 ? (
        <p className="sal-muted">
          {result.message ?? "No places matched your filters."}
        </p>
      ) : (
        <ul className="sal-list">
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
                    {place.address ?? place.city ?? "Seattle"}
                    {place.distance_m !== null && place.distance_m !== undefined
                      ? ` · ${place.distance_m} ${result.distance_unit}`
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
    </section>
  );
}
