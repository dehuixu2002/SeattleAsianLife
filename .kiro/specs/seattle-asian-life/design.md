# SeattleAsianLife — Design Specification (Kiro Spec)

**Status:** Proposed architecture for team review  
**Primary Course Document:** [Component Specification](../../../docs/component_specification.md)  
**Requirements Reference:** [requirements.md](./requirements.md)

> This document extends [docs/component_specification.md](../../../docs/component_specification.md) with concrete module boundaries, canonical DataFrame dtypes, and typed Python signatures. Full business logic is deferred to implementation branches.

---

## 1. Package Structure & Proposed Component Boundaries

```text
src/SeattleAsianLife/
├── __init__.py               # Public exports & version metadata
├── models.py                 # Shared schemas, Pandas dtypes, TypedDict contracts & validators
├── data_loader.py            # Place Data Engineering (Yan15T): shared file readers + place loader
├── data_processing.py        # Place Data Engineering (Yan15T): text/address helpers + place cleaning
├── inspection_processing.py  # Food Inspection (EvanFan1213): King County load & inspection cleaning
├── matching.py               # Food Inspection (EvanFan1213): establishment-to-place matching
├── inspections.py            # Food Inspection (EvanFan1213): multi-violation grouping & history API
├── transportation_data.py    # Technical Lead (dehuixu2002): transportation data acquisition & cleaning
├── geospatial.py             # Technical Lead (dehuixu2002): coordinate validation & Haversine meters math
├── accessibility.py          # Technical Lead (dehuixu2002): transit, bike & car parking queries
├── search.py                 # Technical Lead (dehuixu2002): keyword/category/budget/proximity search
├── app.py                    # Application & Viz (xinyz62): search/detail/inspection/accessibility UI
├── visualization.py          # Application & Viz (xinyz62): map rendering & distinguishable markers
└── my_module.py              # Existing initial setup placeholder
```

*(All named assignments remain provisional until all four team members confirm the team agreement.)*

**Boundary clarification:**
- **Place Data Engineering (`data_loader.py`, `data_processing.py`):** Owns shared CSV/JSON readers, shared text/address normalization helpers, and place ingestion, classification, deduplication, and provenance.
- **Food Inspection and Entity Matching (`inspection_processing.py`, `matching.py`, `inspections.py`):** Owns King County inspection acquisition and cleaning (reusing shared file/text helpers), entity matching, multi-violation grouping, and inspection history/policies.
- **Search, Transportation Data, and Geospatial Accessibility (`transportation_data.py`, `geospatial.py`, `accessibility.py`, `search.py`):** Owns transportation snapshot acquisition & normalization, meter-based Haversine distance, spatial queries, nearby facility APIs, and place search/filtering.
- **Application and Visualization (`app.py`, `visualization.py`):** Owns UI framework integration, filter controls, result/detail rendering, and map markers.

---

## 2. System Architecture & Data Flow

```mermaid
flowchart LR
    OSM["Place Snapshots<br/>(OpenStreetMap)"] --> PL["data_loader.py + data_processing.py"]
    TR["Transportation Snapshots<br/>(GTFS, Seattle GIS, OSM)"] --> TD["transportation_data.py"]
    KC["Inspection Snapshots<br/>(King County r878-4sxa)"] --> IP["inspection_processing.py"]
    PL -. "shared CSV/text helpers" .-> TD
    PL -. "shared CSV/text helpers" .-> IP

    PL -->|"places_df"| SE["search.py"]
    PL -->|"places_df"| MAT["matching.py"]
    IP -->|"inspections_df"| MAT
    MAT -->|"matches_df"| INS["inspections.py"]
    IP -->|"inspections_df"| INS

    TD -->|"facilities_df"| ACC["accessibility.py"]
    GEO["geospatial.py<br/>(Meters Distance & Radius)"] --> SE
    GEO --> ACC

    SE -->|"SearchResult"| UI["app.py + visualization.py"]
    INS -->|"InspectionSummary / History"| UI
    ACC -->|"AccessibilitySummary"| UI
```

---

## 3. Canonical Data Types, Distance Unit & Shared Contracts

All schemas, Pandas nullable dtype maps, and `TypedDict` definitions reside in [models.py](../../../src/SeattleAsianLife/models.py):

- **Canonical DataFrame Dtypes:**
  - String IDs & codes preserving leading zeros (`"string"`): `place_id`, `source_id`, `inspection_id`, `establishment_id`, `inspection_serial_num`, `zip_code`, `parcel_number`, `route_ids`.
  - Nullable floats (`"Float64"`): `latitude`, `longitude`, `price`, `inspection_score`, `violation_points`, `match_score`.
  - Nullable integers (`"Int64"`): `capacity`.
  - Dates: `"datetime64[ns]"` in cleaned `inspections_df`; ISO `YYYY-MM-DD` strings in serialized `InspectionEvent`.
- **Missing Value & Strict JSON Conventions:** `""` in CSV -> `pd.NA`/`pd.NaT` in Pandas DataFrames -> `None` (`null` in JSON) in public `TypedDict` returns. Invalid `destination` and invalid/non-finite `radius_m` return `None` in `NearbyFacilitiesResult` and `AccessibilitySummary` so strict JSON serialization (`allow_nan=False`) always succeeds without fabricating numeric defaults.
- **Per-Category `source_availability`:** `AccessibilitySummary` exposes optional `source_availability` (`transit`, `bicycle_parking`, `car_parking` with `status` in `available | empty | not_loaded | error`). Note that this status is category-level rather than per sub-source (e.g., `car_parking` combines `seattle_offstreet` and `seattle_street`; partial failure within a category is not split automatically unless callers inspect per-manifest status or `facility_type` counts).
- **Canonical Distance Unit:** `meters` (`float`) internally across all spatial and search APIs (`distance_m`, `radius_m`, `distance_unit="meters"`), converted to `km` (`/ 1000.0`) or `mi` (`/ 1609.344`) only in UI presentation.

---

## 4. Public Function Signatures & Behavioral Contracts

### `data_loader.py` & `data_processing.py` (Place Data Engineering)

```python
def read_csv_records(source: str | Path, dtypes: Mapping[str, str] | None = None) -> pd.DataFrame: ...
def load_places(source: str | Path) -> tuple[pd.DataFrame, SourceMetadata]: ...
def normalize_text(value: str | None) -> str: ...
def normalize_address(address: str | None) -> str: ...
def clean_places(raw_places: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]: ...
```
- *Error behavior:* `load_places` raises `DataLoadError` on unreadable/malformed sources or missing required columns.
- *Missing data:* Optional fields stay `pd.NA`; invalid/duplicate rows go to `flagged_review_df`.

### `inspection_processing.py`, `matching.py` & `inspections.py` (Food Inspection & Entity Matching)

```python
def load_inspections(source: str | Path) -> tuple[pd.DataFrame, SourceMetadata]: ...
def clean_inspections(raw_inspections: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]: ...
def match_inspections(places: pd.DataFrame, inspections: pd.DataFrame) -> pd.DataFrame: ...
def get_inspection_history(place_id: str, inspections: pd.DataFrame, matches: pd.DataFrame) -> InspectionHistoryResult: ...
def get_latest_inspection(place_id: str, inspections: pd.DataFrame, matches: pd.DataFrame) -> InspectionSummary: ...
```
- *Missing/Uncertain behavior:* `unmatched` -> `status="unavailable"`, `inspections=[]`; `uncertain` -> `status="uncertain"`, `inspections=[]`; retrieval/input error -> `status="error"`. Always carries `INSPECTION_DISCLAIMER`.

### `transportation_data.py`, `geospatial.py`, `accessibility.py` & `search.py` (Technical Lead / Core)

```python
def load_transportation_facilities(source: str | Path, facility_source_type: str) -> tuple[pd.DataFrame, SourceMetadata]: ...
def resolve_manifest_snapshot(manifest_path: str | Path, *, verify_checksum: bool = True) -> tuple[Path, dict[str, Any]]: ...
def load_transportation_snapshot(manifest_path: str | Path, facility_source_type: str | None = None, *, verify_checksum: bool = True) -> tuple[pd.DataFrame, dict[str, Any]]: ...
def clean_transportation_facilities(raw_facilities: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]: ...

def validate_coordinates(lat: Any, lon: Any) -> bool: ...
def calculate_distance(origin: tuple[float, float], destination: tuple[float, float]) -> float: ...
def find_nearby_facilities(
    destination: tuple[float, float],
    facilities: pd.DataFrame | None,
    radius_m: float,
    facility_type: FacilityType | tuple[FacilityType, ...] | None = None,
) -> NearbyFacilitiesResult: ...

def get_nearby_transit_stops(destination: tuple[float, float], transit_data: pd.DataFrame | None, radius_m: float = 500.0) -> NearbyFacilitiesResult: ...
def get_nearby_bicycle_parking(destination: tuple[float, float], bicycle_parking_data: pd.DataFrame | None, radius_m: float = 300.0) -> NearbyFacilitiesResult: ...
def get_nearby_car_parking(destination: tuple[float, float], parking_data: pd.DataFrame | None, radius_m: float = 500.0) -> NearbyFacilitiesResult: ...
def get_destination_accessibility(
    place_id: str,
    place_coords: tuple[float | None, float | None],
    transportation_data: pd.DataFrame | None,
    mode: TransportationMode | None = None,
    radius_m: float = 500.0,
    source_statuses: Mapping[str, str | Mapping[str, Any]] | None = None,
) -> AccessibilitySummary: ...

def search_places(
    places: pd.DataFrame,
    keyword: str | None = None,
    category: PlaceCategory | None = None,
    cuisine: str | None = None,
    max_price: float | None = None,
    origin: tuple[float, float] | None = None,
    max_distance_m: float | None = None,
) -> SearchResult: ...
```
- *Empty/Missing/Error behavior:* Invalid destination coordinates return `status="invalid_coordinates"` cleanly (no crash); valid queries with 0 nearby facilities return `status="empty"` with empty lists; `search_places` returns `status="empty"` with `places=[]` on zero matches and `status="invalid_origin"` on invalid `origin`; unknown prices (`pd.NA`) never satisfy `max_price`.

### `app.py` & `visualization.py` (Application and Visualization)

```python
def build_place_summary(
    place: PlaceSearchRecord,
    inspection_summary: InspectionSummary,
    accessibility_summary: AccessibilitySummary,
) -> PlaceDetailSummary: ...
```
