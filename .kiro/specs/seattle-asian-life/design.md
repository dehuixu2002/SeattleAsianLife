# SeattleAsianLife — Design Specification (Kiro Spec)

**Status:** Proposed architecture for team review  
**Primary Course Document:** [Component Specification](../../../docs/component_specification.md)  
**Requirements Reference:** [requirements.md](./requirements.md)

> This document extends [docs/component_specification.md](../../../docs/component_specification.md) with concrete module boundaries, canonical DataFrame dtypes, and typed Python signatures. Full business logic is deferred to implementation branches.

---

## 1. Package Structure & Logical Component Boundaries

```text
src/SeattleAsianLife/
├── __init__.py            # Public exports & version metadata
├── models.py              # Shared schemas, Pandas dtypes, TypedDict contracts & lightweight validators
├── data_loader.py         # General Data Processing: shared file readers + place & facility loaders
├── data_processing.py     # General Data Processing: text/address helpers + place & facility cleaning
├── inspections.py         # Food Inspection Integration: inspection load/clean, matching & grouped history
├── geospatial.py          # Search & Geospatial: coordinate validation & Haversine meter calculations
├── accessibility.py       # Search & Geospatial: transit, bike & car parking accessibility queries
├── search.py              # Search & Geospatial: keyword/category/cuisine/budget/proximity filtering
├── app.py                 # User Interface: search/detail/inspection/accessibility presentation & map views
└── my_module.py           # Existing initial setup placeholder
```

**Boundary clarification:**
- **General Data Processing (`data_loader.py`, `data_processing.py`)** owns shared CSV/JSON readers and place/transportation ingestion & normalization.
- **Food Inspection Integration (`inspections.py`)** owns inspection-specific acquisition/normalization (reusing shared file/text helpers), entity matching, multi-violation grouping, and inspection history/policies.
- **Search & Geospatial Accessibility (`search.py`, `geospatial.py`, `accessibility.py`)** owns destination filtering, meter-based Haversine distance, and nearby facility queries.
- **User Interface (`app.py`)** owns presentation and map rendering.

*(Any named team ownership in planning documents remains provisional and on hold pending team confirmation.)*

---

## 2. System Architecture & Data Flow

```mermaid
flowchart LR
    OSM["Place Snapshots<br/>(OpenStreetMap)"] --> DL["data_loader.py + data_processing.py<br/>(Shared I/O, Places & Facilities)"]
    TR["Transportation Snapshots<br/>(GTFS, Seattle GIS, OSM)"] --> DL
    KC["Inspection Snapshots<br/>(King County r878-4sxa)"] --> IM["inspections.py<br/>(Inspection Load/Clean, Match & History)"]
    DL -. "shared CSV/text helpers" .-> IM

    DL -->|"places_df"| SE["search.py"]
    DL -->|"facilities_df"| ACC["accessibility.py"]
    DL -->|"places_df"| IM

    GEO["geospatial.py<br/>(Meters Distance & Radius)"] --> SE
    GEO --> ACC

    SE -->|"SearchResult"| UI["app.py"]
    IM -->|"InspectionSummary / History"| UI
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
- **Missing Value Conventions:** `""` in CSV -> `pd.NA`/`pd.NaT` in Pandas DataFrames -> `None` in public `TypedDict` returns.
- **Canonical Distance Unit:** `meters` (`float`) internally across all spatial and search APIs (`distance_m`, `radius_m`, `distance_unit="meters"`), converted to `km` (`/ 1000.0`) or `mi` (`/ 1609.344`) only in UI presentation.

---

## 4. Public Function Signatures & Behavioral Contracts

### `data_loader.py` & `data_processing.py` (General Data Processing)

```python
def read_csv_records(source: str | Path, dtypes: Mapping[str, str] | None = None) -> pd.DataFrame: ...
def load_places(source: str | Path) -> tuple[pd.DataFrame, SourceMetadata]: ...
def load_transportation_facilities(source: str | Path, facility_source_type: str) -> tuple[pd.DataFrame, SourceMetadata]: ...

def normalize_text(value: str | None) -> str: ...
def normalize_address(address: str | None) -> str: ...
def clean_places(raw_places: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]: ...
def clean_transportation_facilities(raw_facilities: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]: ...
```
- *Error behavior:* `load_*` raises `DataLoadError` on unreadable/malformed sources or missing required columns.
- *Missing data:* Optional fields stay `pd.NA`; invalid/duplicate rows go to `flagged_review_df`.

### `inspections.py` (Food Inspection Integration)

```python
def load_inspections(source: str | Path) -> tuple[pd.DataFrame, SourceMetadata]: ...
def clean_inspections(raw_inspections: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]: ...
def match_inspections(places: pd.DataFrame, inspections: pd.DataFrame) -> pd.DataFrame: ...
def get_inspection_history(place_id: str, inspections: pd.DataFrame, matches: pd.DataFrame) -> InspectionHistoryResult: ...
def get_latest_inspection(place_id: str, inspections: pd.DataFrame, matches: pd.DataFrame) -> InspectionSummary: ...
```
- *Missing/Uncertain behavior:* `unmatched` -> `status="unavailable"`, `inspections=[]`; `uncertain` -> `status="uncertain"`, `inspections=[]`; retrieval/input error -> `status="error"`. Always carries `INSPECTION_DISCLAIMER`.

### `geospatial.py`, `accessibility.py` & `search.py` (Search & Geospatial Accessibility)

```python
def validate_coordinates(lat: Any, lon: Any) -> bool: ...
def calculate_distance(origin: tuple[float, float], destination: tuple[float, float]) -> float: ...
def find_nearby_facilities(
    destination: tuple[float, float],
    facilities: pd.DataFrame,
    radius_m: float,
    facility_type: FacilityType | tuple[FacilityType, ...] | None = None,
) -> NearbyFacilitiesResult: ...

def get_nearby_transit_stops(destination: tuple[float, float], transit_data: pd.DataFrame, radius_m: float = 500.0) -> NearbyFacilitiesResult: ...
def get_nearby_bicycle_parking(destination: tuple[float, float], bicycle_parking_data: pd.DataFrame, radius_m: float = 300.0) -> NearbyFacilitiesResult: ...
def get_nearby_car_parking(destination: tuple[float, float], parking_data: pd.DataFrame, radius_m: float = 500.0) -> NearbyFacilitiesResult: ...
def get_destination_accessibility(
    place_id: str,
    place_coords: tuple[float | None, float | None],
    transportation_data: pd.DataFrame,
    mode: TransportationMode | None = None,
    radius_m: float = 500.0,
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

### `app.py` (User Interface)

```python
def build_place_summary(
    place: PlaceSearchRecord,
    inspection_summary: InspectionSummary,
    accessibility_summary: AccessibilitySummary,
) -> PlaceDetailSummary: ...
```
