# SeattleAsianLife — Design Specification (Kiro Spec)

**Status:** Proposed architecture for team review  
**Primary Course Document:** [Component Specification](../../../docs/component_specification.md)  
**Requirements Reference:** [requirements.md](./requirements.md)

> This document extends [docs/component_specification.md](../../../docs/component_specification.md) with concrete module boundaries, data contracts, and Python function signatures. Full business logic is deferred to the four implementation branches.

---

## 1. Package Structure & Proposed Workstreams

```text
src/SeattleAsianLife/
├── __init__.py            # Public exports & version metadata
├── models.py              # Shared schemas (PLACES, INSPECTIONS, MATCHES, FACILITIES) & DataLoadError
├── data_loader.py         # Data Engineering (Yan15T): Place, inspection & transportation loading
├── data_processing.py     # Data Engineering (Yan15T): Normalization, deduplication, flagged review rows
├── inspections.py         # Food Inspection Integration (EvanFan1213): Matching & grouped history
├── geospatial.py          # Technical Lead / Core (dehuixu2002): Coordinate validation & Haversine queries
├── accessibility.py       # Technical Lead / Core (dehuixu2002): Transit, bike & car parking accessibility
├── search.py              # Technical Lead / Core (dehuixu2002): Keyword/category/budget/proximity search
├── app.py                 # UI & Visualization (xinyz62): Search UI, details, inspections & map markers
└── my_module.py           # Existing initial setup placeholder
```

*(All four workstream assignments are proposed and subject to team confirmation.)*

---

## 2. System Architecture & Data Flow

```mermaid
flowchart LR
    OSM["OpenStreetMap<br/>(Places & Bike/Parking)"] --> DL["data_loader.py"]
    KC["King County Inspections<br/>(r878-4sxa)"] --> DL
    TR["Transit & Parking Data<br/>(KCM/ST GTFS, Seattle GIS)"] --> DL

    DL --> DP["data_processing.py<br/>(Pandas Cleaning & Normalization)"]

    DP -->|"places_df"| SE["search.py"]
    DP -->|"inspections_df"| IM["inspections.py"]
    DP -->|"facilities_df"| ACC["accessibility.py"]

    GEO["geospatial.py<br/>(Distance & Radius Queries)"] --> SE
    GEO --> ACC

    SE --> UI["app.py<br/>(UI & Map Visualization)"]
    IM --> UI
    ACC --> UI
```

---

## 3. Shared Data Contracts

Canonical column tuples and TypedDicts live in [models.py](../../../src/SeattleAsianLife/models.py):

- **Place contract (`PLACES_COLUMNS`):** `place_id` (internal), `name`, `category`, `cuisine`, `address`, `city`, `zip_code`, `latitude`, `longitude`, `price`, `website`, `opening_hours`, `source`, `source_id` (external), `updated_at`.
- **Inspection contract (`INSPECTIONS_COLUMNS`):** `inspection_id` (internal), `establishment_id` (external `business_id`), `inspection_serial_num` (external event ID), `business_name`, `address`, `city`, `zip_code`, `inspection_date`, `inspection_type`, `inspection_result`, `inspection_score`, `grade`, `inspection_closed_business`, `violation_type`, `violation_description`, `violation_points`, `source`.
- **Match contract (`MATCHES_COLUMNS`):** `place_id`, `establishment_id`, `match_status` (`"confirmed"` | `"uncertain"` | `"unmatched"`), `match_method`, `match_score`.
- **Transportation facility contract (`FACILITIES_COLUMNS`):** `facility_id` (internal), `facility_type` (`bus_stop` | `light_rail_station` | `bicycle_rack` | `car_parking_lot` | `parking_garage` | `street_parking`), `name`, `latitude`, `longitude`, `address`, `capacity`, `parking_rate`, `operating_hours`, `restrictions`, `route_ids`, `source`, `source_id` (external), `updated_at`.

Facility-specific attributes (`capacity`, `parking_rate`, `operating_hours`, `restrictions`, `route_ids`) remain nullable (`pd.NA`/`None`) for unrelated facility types.

---

## 4. Proposed Public Interfaces

### `data_loader.py` & `data_processing.py` (Data Engineering)

```python
def load_places(source: str | Path) -> tuple[pd.DataFrame, dict[str, Any]]: ...
def load_inspections(source: str | Path) -> tuple[pd.DataFrame, dict[str, Any]]: ...
def load_transportation_facilities(source: str | Path, facility_source_type: str) -> tuple[pd.DataFrame, dict[str, Any]]: ...

def normalize_text(value: str | None) -> str: ...
def normalize_address(address: str | None) -> str: ...
def clean_places(raw_places: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]: ...
def clean_inspections(raw_inspections: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]: ...
def clean_transportation_facilities(raw_facilities: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]: ...
```

### `inspections.py` (Food Inspection Integration)

```python
def match_inspections(places: pd.DataFrame, inspections: pd.DataFrame) -> pd.DataFrame: ...
def get_inspection_history(place_id: str, inspections: pd.DataFrame, matches: pd.DataFrame) -> dict[str, Any]: ...
def get_latest_inspection(place_id: str, inspections: pd.DataFrame, matches: pd.DataFrame) -> dict[str, Any]: ...
```

### `geospatial.py` & `accessibility.py` (Geospatial & Transportation Accessibility)

```python
def validate_coordinates(lat: float | None, lon: float | None) -> bool: ...
def calculate_distance(origin: tuple[float, float], destination: tuple[float, float]) -> float: ...
def find_nearby_facilities(
    destination: tuple[float, float],
    facilities: pd.DataFrame,
    radius_m: float,
    facility_type: str | tuple[str, ...] | None = None,
) -> pd.DataFrame: ...

def get_nearby_transit_stops(destination: tuple[float, float], transit_data: pd.DataFrame, radius_m: float = 500.0) -> pd.DataFrame: ...
def get_nearby_bicycle_parking(destination: tuple[float, float], bicycle_parking_data: pd.DataFrame, radius_m: float = 300.0) -> pd.DataFrame: ...
def get_nearby_car_parking(destination: tuple[float, float], parking_data: pd.DataFrame, radius_m: float = 500.0) -> pd.DataFrame: ...
def get_destination_accessibility(
    place_id: str,
    place_coords: tuple[float | None, float | None],
    transportation_data: pd.DataFrame,
    radius_m: float = 500.0,
) -> dict[str, Any]: ...
```

### `search.py` & `app.py`

```python
def search_places(
    places: pd.DataFrame,
    keyword: str | None = None,
    category: str | None = None,
    cuisine: str | None = None,
    max_price: float | None = None,
    origin: tuple[float, float] | None = None,
    max_distance_km: float | None = None,
) -> pd.DataFrame: ...

def build_place_summary(
    place_row: pd.Series,
    latest_inspection: dict[str, Any],
    accessibility_summary: dict[str, Any] | None = None,
) -> dict[str, Any]: ...
```

---

## 5. Missing-Value, Distance, and Testing Policies

1. **Straight-line vs. Network Distance:** `calculate_distance` returns straight-line Haversine meters. UI and documentation must never represent it as actual walking distance or travel time.
2. **Static Capacity vs. Real-Time Vacancy:** Bicycle rack `capacity` and parking `DEA_STALLS` represent static facility capacity only.
3. **Missing Data:** Missing prices, missing inspection records, and missing rates/capacities stay explicit nulls (`pd.NA`/`None`).
4. **Geospatial & Accessibility Test Matrix:** Unit tests must cover identical coordinates (`0.0`), known Seattle distances, invalid/missing coordinates, radius filtering, exact boundary (`distance == radius_m`), empty results, ascending distance sorting, missing parking rates/capacities, all 6 `facility_type` values, and UI integration.
