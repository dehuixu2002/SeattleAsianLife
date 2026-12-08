# SeattleAsianLife — Design Specification (Kiro Spec — Architecture V2)

**Status:** Architecture V2 update proposed for team review
**Primary Course Document:** [Component Specification](../../../docs/component_specification.md)
**Requirements Reference:** [requirements.md](./requirements.md)

> This document extends [docs/component_specification.md](../../../docs/component_specification.md) with module & directory boundaries, canonical DataFrame dtypes, FastAPI REST contracts, React component props/mocks, and Parking Contract V2 specifications. Production FastAPI, React, and Parking V2 code are deferred until Architecture V2 approval.

---

## 1. Repository & Component Structure (Architecture V2)

```text
SeattleAsianLife/
├── src/SeattleAsianLife/
│   ├── __init__.py               # Public exports & version metadata
│   ├── models.py                 # Shared schemas, Pandas dtypes, TypedDict contracts & validators
│   ├── data_loader.py            # Place Data Engineering (Yan15T): shared CSV/JSON readers + load_places
│   ├── data_processing.py        # Place Data Engineering (Yan15T): normalization + clean_places
│   ├── inspection_processing.py  # Food Inspection (EvanFan1213): King County load & cleaning
│   ├── matching.py               # Food Inspection (EvanFan1213): establishment-to-place matching
│   ├── inspections.py            # Food Inspection (EvanFan1213): multi-violation grouping & history API
│   ├── transportation_data.py    # Core / Transport (dehuixu2002, PR #31): GTFS & SDOT snapshot loader/cleaner
│   ├── parking_enrichment.py     # Proposed V2 (dehuixu2002): offline OSM PBF extraction & SDOT-OSM resolution
│   ├── geospatial.py             # Core / Transport (dehuixu2002, PR #31): coordinate checks & Haversine meters
│   ├── accessibility.py          # Core / Transport (dehuixu2002, PR #31): transit, bike & car parking queries
│   ├── search.py                 # Core / Search (dehuixu2002, PR #31): keyword/category/budget/proximity filter
│   ├── api/                      # Proposed V2 (dehuixu2002): FastAPI + Uvicorn + Pydantic REST layer
│   │   ├── app.py                # FastAPI factory, CORS for local Vite dev, exception handlers
│   │   ├── dependencies.py       # Startup snapshot loader & in-memory DataFrame/manifest cache
│   │   └── schemas.py            # Pydantic v2 response/error DTOs mirroring models.py
│   └── my_module.py              # Initial setup placeholder
└── frontend/                     # Proposed V2: Single official React + TypeScript + Vite web app
    └── src/
        ├── types/                # David: TypeScript DTOs synced with FastAPI OpenAPI / models.py
        ├── api/                  # David: HTTP client + switchable mock API fixtures (Mock-first unblocker)
        ├── hooks/                # David: usePlaceSearch, usePlaceDetail, useDataStatus
        └── components/
            ├── search/           # David: keyword, category, cuisine, budget, UW origin & radius inputs
            ├── results/          # David: sorted destination list, empty/error states, selection callback
            ├── map/              # Johnson: React Leaflet map, destination & transit/bike/parking layers
            ├── details/          # Johnson: place header, missing-field badges, directions link, layout
            ├── inspections/      # Johnson: inspection summary, history timeline, violation rows, disclaimers
            ├── accessibility/    # Johnson: mode tabs, nearby stop/rack cards, source_availability notices
            └── parking/          # Johnson: 3-group parking controls, access/verification tags, static caveats
```

*(Assignments beyond PR #26 remain pending Amendment 1 team confirmation. No existing Streamlit files exist on `feature/ui`, so zero teammate code is overwritten.)*

---

## 2. System Architecture V2 & Data Flow

```mermaid
flowchart LR
    subgraph Snapshots["Local Snapshots (data/raw/, gitignored)"]
        P_RAW["Places Extract"]
        K_RAW["King County r878-4sxa"]
        T_RAW["Metro / Sound Transit GTFS & Seattle GIS"]
        O_RAW["BBBike Seattle.osm.pbf (ODbL, separate layer)"]
    end

    subgraph Core["SeattleAsianLife Python Core (Directly Importable)"]
        PL["data_loader + data_processing"]
        INS_P["inspection_processing + matching + inspections"]
        TR["transportation_data + parking_enrichment"]
        CORE_Q["search + geospatial + accessibility"]
    end

    subgraph API["FastAPI + Uvicorn (feature/api)"]
        REST["GET /api/v1/{places, places/{id}, inspections, accessibility, health, data-status}"]
    end

    subgraph FE["React + TypeScript + React Leaflet (frontend/)"]
        FE_D["David: types / api (+mocks) / hooks / search / results"]
        FE_J["Johnson: map / details / inspections / accessibility / parking"]
    end

    P_RAW --> PL --> CORE_Q
    P_RAW --> INS_P
    K_RAW --> INS_P
    T_RAW --> TR --> CORE_Q
    O_RAW --> TR
    CORE_Q --> REST
    INS_P --> REST
    REST <-->|"Strict JSON over HTTP (or Mocks in Phase B/C)"| FE_D
    FE_D <-->|"Props & Selection Callbacks"| FE_J
```

---

## 3. Canonical Data Types, Units & Parking Contract V2

All existing schemas, Pandas nullable dtypes, and `TypedDict` contracts live in [models.py](../../../src/SeattleAsianLife/models.py):

- **Canonical DataFrame Dtypes:**
  - Leading-zero string IDs & codes (`"string"`): `place_id`, `source_id`, `inspection_id`, `establishment_id`, `inspection_serial_num`, `zip_code`, `parcel_number`, `route_ids`.
  - Nullable floats (`"Float64"`): `latitude`, `longitude`, `price`, `inspection_score`, `violation_points`, `match_score`.
  - Nullable integers (`"Int64"`): `capacity`.
  - Dates: `"datetime64[ns]"` in cleaned `inspections_df`; ISO `YYYY-MM-DD` strings in serialized `InspectionEvent`.
- **Missing Value & Strict JSON Conventions:** `""` in CSV -> `pd.NA`/`pd.NaT` in Pandas DataFrames -> `None` (`null` in JSON) in public `TypedDict` and FastAPI REST returns. Invalid `destination` and invalid/non-finite `radius_m` return `None` in `NearbyFacilitiesResult` and `AccessibilitySummary` so strict JSON serialization (`allow_nan=False`) always succeeds without fabricating numeric defaults.
- **Per-Category `source_availability`:** `AccessibilitySummary` exposes optional `source_availability` (`transit`, `bicycle_parking`, `car_parking` with `status` in `available | empty | not_loaded | error`). Availability is tracked per category rather than per sub-source (e.g., `car_parking` combines `seattle_offstreet` and `seattle_street`; `/api/v1/data-status` and manifest counts expose sub-source status when needed).
- **Canonical Distance Unit:** `meters` (`float`) internally and in API responses (`distance_m`, `radius_m`, `distance_unit="meters"`), converted to `km` (`/ 1000.0`) or `mi` (`/ 1609.344`) only in UI presentation.
- **Parking Contract V2 Extension (Proposed — Pending Approval):**
  - Preserves all 6 `FACILITY_TYPES` (`bus_stop`, `light_rail_station`, `bicycle_rack`, `car_parking_lot`, `parking_garage`, `street_parking`) and adds **`offstreet_parking_unknown`**.
  - Separates `access_status` (`public`, `permissive`, `customers`, `permit`, `private`, `prohibited`, `unknown`), `verification_status` (`source_verified`, `cross_source_matched`, `manually_verified`, `unverified`, `conflict_flagged`), `pricing_status` (`paid`, `free`, `free_with_validation`, `unknown`), `source_provenance`, and `conflict_details`.
  - Conservative matching rules (`feature/offstreet-parking`) re-audit all 57 high-confidence PoC matches (especially the 22 operator-brand + polygon pairs), prohibit matching on operator brand alone, flag `1:N`/`N:1` and duplicate OSM geometry collisions, keep private/prohibited facilities out of public parking recommendations, and preserve unknown values without defaulting to `car_parking_lot`, `public`, or `free`.

---

## 4. Python Core Contracts (Implemented & Source of Truth)

Existing function signatures in `data_loader.py`, `data_processing.py`, `inspection_processing.py`, `matching.py`, `inspections.py`, `transportation_data.py`, `geospatial.py`, `accessibility.py`, and `search.py` remain the **single source of truth** for business logic. TypeScript components must never reimplement Haversine math, keyword search, price exclusion, violation grouping, or `source_availability` aggregation.

### Implemented Search, Transportation & Accessibility Signatures (Merged via PR #31)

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

---

## 5. REST API v1 Contract Proposal (`/api/v1`)

All endpoints return strict JSON (`application/json`, `allow_nan=False`) validated by Pydantic v2 models. OpenAPI 3.1 documentation is served automatically at `/openapi.json` and `/docs` so TypeScript interfaces in `frontend/src/types/` stay synchronized with FastAPI schemas.

### Endpoint Summary

| Endpoint | Backing Python Module | Success (`200`) | Error / Missing Statuses |
| --- | --- | --- | --- |
| `GET /api/v1/places` | `search.search_places` | `PlacesSearchResponse` (`status`: `"results"` \| `"empty"`) | `422` invalid query/coord range; `503` places store not loaded |
| `GET /api/v1/places/{place_id}` | Places DataFrame + `get_latest_inspection` summary | `PlaceDetailMetaResponse` with optional nullable `accessibility_summary` | `404` unknown `place_id`; `503` places store not loaded |
| `GET /api/v1/places/{place_id}/inspections` | `inspections.get_inspection_history` + `get_latest_inspection` | `InspectionHistoryResponse` (`status`: `"available"` \| `"unavailable"` \| `"uncertain"` \| `"error"`) | `404` unknown `place_id`; `503` if places store unloaded |
| `GET /api/v1/places/{place_id}/accessibility` | `accessibility.get_destination_accessibility` | `AccessibilityResponse` (`status`: `"available"` \| `"empty"` \| `"invalid_coordinates"` \| `"unavailable"` \| `"error"`) | `404` unknown `place_id`; `422` invalid query param (`mode`, negative/oversized `radius_m`) |
| `GET /api/v1/health` | Runtime app state | `{"status": "ok" \| "degraded", "package_version": "...", "api_version": "v1"}` | `503` critical startup error |
| `GET /api/v1/data-status` | Snapshot manifests | Per-source metadata (`places`, `inspections`, `metro_gtfs`, `sound_transit_gtfs`, `seattle_bike`, `seattle_offstreet`, `seattle_street`, `osm_parking`) | `200` always reports each dataset's `"loaded"` \| `"not_loaded"` \| `"error"` |

### Query Parameters & Validation Rules

- **`GET /api/v1/places`:**
  - `keyword?: string` (trimmed; empty treated as unset)
  - `category?: "restaurant" | "cafe" | "grocery" | "cultural" | "other"`
  - `cuisine?: string` (single normalized cuisine filter token matching complete tokens inside stored semicolon-separated `cuisine` strings such as `"chinese;noodles"`; stored `PlaceRecord.cuisine` remains `string | null`)
  - `max_price?: number` (`>= 0`, excludes places with `price: null`)
  - `origin_lat?: number` (`[-90, 90]`) & `origin_lon?: number` (`[-180, 180]`) — **paired rule:** supplying only one returns HTTP `422`
  - `max_distance_m?: number` (`>= 0`, `<= 50000`) — requires `origin_lat` and `origin_lon` (otherwise HTTP `422`)
  - `limit?: number = 50` (`1..200`), `offset?: number = 0` (`>= 0`)
- **`GET /api/v1/places/{place_id}/accessibility`:**
  - `mode?: "walking" | "cycling" | "transit" | "driving"`
  - `radius_m?: number = 500` (`0 <= radius_m <= 5000`)
  - `include_restricted_parking?: boolean = true` (keeps `customers`/`permit` in `car_parking`, never `private`/`prohibited` in public recommendations)
  - `include_unverified_parking?: boolean = false` (hidden by default per UI policy)

### Error Envelope Structure (`400` / `404` / `422` / `503`)

```json
{
  "error": {
    "code": "INVALID_QUERY_PARAMETERS",
    "message": "origin_lat and origin_lon must both be provided when max_distance_m is set.",
    "details": [{"field": "max_distance_m", "reason": "missing_origin"}]
  }
}
```

### Representative Mock JSON Responses

**1. `GET /api/v1/places?keyword=Chinese&category=restaurant&max_price=20&origin_lat=47.6559&origin_lon=-122.3095&max_distance_m=1500&limit=50&offset=0` (`200 OK`)**

```json
{
  "status": "results",
  "total_count": 1,
  "returned_count": 1,
  "limit": 50,
  "offset": 0,
  "distance_unit": "meters",
  "origin": [47.6559, -122.3095],
  "distance_caveat": "Distances are straight-line geographic distances in meters, not actual walking, cycling, or driving route distances or travel times.",
  "places": [
    {
      "place_id": "plc-001",
      "name": "Ave Sichuan Noodles",
      "category": "restaurant",
      "cuisine": "Chinese",
      "address": "4210 University Way NE",
      "city": "Seattle",
      "zip_code": "98105",
      "latitude": 47.6584,
      "longitude": -122.3131,
      "price": 15.0,
      "website": "https://example.org/ave-noodles",
      "opening_hours": "11:00-21:30",
      "source": "osm",
      "source_id": "node/1001",
      "updated_at": "2026-11-30T00:00:00Z",
      "distance_m": 387.4
    }
  ]
}
```

*Empty result (`200 OK`):* `{"status": "empty", "total_count": 0, "returned_count": 0, "limit": 50, "offset": 0, "distance_unit": "meters", "places": []}`

**2. `GET /api/v1/places/plc-001/inspections` (`200 OK`, missing/uncertain examples)**

```json
{
  "place_id": "plc-001",
  "status": "uncertain",
  "match_status": "uncertain",
  "establishment_id": null,
  "source": "Public Health - Seattle & King County",
  "disclaimer": "Historical inspection records reflect conditions observed on the recorded inspection date and do not guarantee current food safety.",
  "latest_inspection": null,
  "inspections": [],
  "message": "Candidate establishment match is ambiguous and withheld from confirmed inspection display."
}
```

**3. `GET /api/v1/places/plc-001/accessibility?mode=driving&radius_m=500&include_unverified_parking=true` (`200 OK`, partial availability)**

```json
{
  "place_id": "plc-001",
  "status": "available",
  "radius_m": 500.0,
  "distance_unit": "meters",
  "distance_caveat": "Distances are straight-line geographic distances in meters, not actual walking, cycling, or driving route distances or travel times.",
  "destination": [47.6584, -122.3131],
  "mode": "driving",
  "transit_stops": [],
  "bicycle_parking": [],
  "car_parking": [
    {
      "facility_id": "sdot-268104",
      "facility_type": "offstreet_parking_unknown",
      "name": "UNIVERSITY BOOK STORE PARKING",
      "latitude": 47.6601,
      "longitude": -122.3125,
      "address": "4315 15TH AVE NE, SEATTLE, WA 98105",
      "capacity": 95,
      "parking_rate": null,
      "operating_hours": null,
      "restrictions": null,
      "route_ids": null,
      "source": "City of Seattle / SDOT",
      "source_id": "268104",
      "updated_at": "2026-12-01T00:00:00Z",
      "distance_m": 194.2,
      "access_status": "unknown",
      "verification_status": "unverified",
      "pricing_status": "unknown"
    }
  ],
  "message": "Parking capacity and rates describe static snapshot information.",
  "source_availability": {
    "transit": {"status": "empty", "record_count": 6295, "nearby_count": 0, "message": "Source loaded but skipped for mode='driving'."},
    "bicycle_parking": {"status": "empty", "record_count": 3824, "nearby_count": 0, "message": "Source loaded but skipped for mode='driving'."},
    "car_parking": {"status": "available", "record_count": 36526, "nearby_count": 1}
  }
}
```

*(Note: When `include_unverified_parking=false` filters out `unverified` parking records in driving mode, `car_parking` returns only verified public/permissive and optionally customer/permit items, while `/api/v1/data-status` still clarifies sub-source load states across `seattle_offstreet`, `seattle_street`, and `osm_parking`. For legacy Python records lacking V2 fields, `feature/api` must derive `access_status`, `verification_status`, `pricing_status`, and provenance strictly from upstream evidence—keeping unsupported attributes as `unknown`/`unverified` without assuming `public` solely from upstream dataset presence—while `responseValidation.ts` accepts explicit JSON `null` on optional nullable fields emitted by Pydantic.)*

---

## 6. Frontend Integration Contracts (`frontend/src/`)

To prevent blocking Johnson (`feature/ui`) on FastAPI backend readiness (`feature/web-foundation` / Issue #35):

- **`frontend/src/types/` (David):** Modular TypeScript contracts (`common.ts`, `places.ts`, `inspections.ts`, `accessibility.ts`, `system.ts`, `components.ts`) strictly mirroring `src/SeattleAsianLife/models.py` (`places`, `distance_m`, `inspections`, `transit_stops`, `bicycle_parking`, `car_parking`, `source_availability`, numeric nullable `price`) alongside clearly annotated Proposed Architecture V2 / Parking V2 extensions (`offstreet_parking_unknown`, `access_status`, `verification_status`, `pricing_status`).
- **`frontend/src/api/` & `frontend/src/mocks/data.ts` (David):** Exports `PlacesApiClient` interface, `createPlacesApiClient()`, `resolveApiConfig()`, `MockPlacesApiClient` (default when `VITE_USE_MOCK_API=true` using `SYNTHETIC_*` datasets derived from `tests/fixtures/` + V2 multi-valued `cuisine` and 3-group parking fixtures), and `HttpPlacesApiClient` targeting `/api/v1/*`. Live backend semicolon-separated `cuisine` filtering depends on pending PR #34 (`fix/cuisine-search`); `MockPlacesApiClient` already performs token-based matching.
- **Root Selection & Shared Hooks (`frontend/src/hooks/` & `App.tsx`, David):**
  - `usePlaceSearch`, `usePlaceDetail`, `usePlaceAccessibility`, and `useDataStatus` with `AbortController` cancellation and runtime validation for HTTP responses
  - Detail, inspection history, and accessibility complete independently. The standalone accessibility query owns mode, radius, and the two parking flags. The map, accessibility, and parking panels consume the same `visibleFacilities` collection.
  - `selectedPlaceId: string | null`, `onSelectPlace: (placeId: string | null) => void`
  - `selectedFacilityId: string | null`, `onSelectFacility: (facilityId: string | null) => void`
  - `activeMode: TransportationMode | ""`
  - `parkingVisibility: { showTransitAndBike: boolean; showPublicPermissive: boolean; showRestrictedCustomer: boolean; showUnverified: boolean }` (defaulting `showUnverified: false`)
  - Standardized async wrapper: `AsyncState<T> = { status: "idle" | "loading" | "success" | "error"; data: T | null; error: ApiErrorPayload | null; lastUpdatedAt: string | null }`
- **Johnson's Visual Component Boundaries (`frontend/src/components/{map,details,inspections,accessibility,parking}/`):** Seeded with typed placeholder shells on `feature/web-foundation`; Johnson replaces them on `feature/ui` while receiving typed props/callbacks above without calling Python modules or duplicating distance math internally. See [docs/frontend_handoff.md](../../../docs/frontend_handoff.md).
