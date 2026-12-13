"""FastAPI application entry point and v1 routes."""

import json
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from SeattleAsianLife import __version__
from SeattleAsianLife.accessibility import _STATIC_NOTICE, get_destination_accessibility
from SeattleAsianLife.models import INSPECTION_DISCLAIMER, PlaceSearchRecord
from SeattleAsianLife.search import search_places

from . import ai_search
from .dependencies import DATASET_LABELS, SnapshotStore, load_snapshots
from .schemas import (
    Accessibility,
    AccessibilityQuery,
    Dataset,
    DataStatus,
    ErrorEnvelope,
    Health,
    InspectionHistory,
    PlaceDetail,
    PlaceQuery,
    PlaceSearch,
)

_INSPECTION_SOURCE = "Public Health - Seattle & King County"
_DETAIL_FIELDS = (
    "cuisine", "address", "city", "zip_code", "latitude", "longitude",
    "price", "website", "opening_hours",
)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, *, field: str | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.field = field


def _error_response(
    status: int, code: str, message: str, details: list[dict[str, str]] | None = None,
) -> JSONResponse:
    error: dict = {"code": code, "message": message}
    if details:
        error["details"] = details
    return JSONResponse({"error": error}, status_code=status)


def _unloaded_places() -> ApiError:
    return ApiError(503, "PLACES_UNAVAILABLE", "The places snapshot is unavailable.")


def _places(store: SnapshotStore) -> pd.DataFrame:
    if store.places is None:
        raise _unloaded_places()
    return store.places


def _lookup_place(store: SnapshotStore, place_id: str) -> PlaceSearchRecord:
    places = _places(store)
    result = search_places(places.loc[places["place_id"].eq(place_id).fillna(False)])
    if result["status"] == "error" or result["total_count"] > 1:
        raise _unloaded_places()
    if not result["places"]:
        raise ApiError(404, "PLACE_NOT_FOUND", "The requested place was not found.")
    return result["places"][0]


def _decode_json_object(value: object) -> dict | None:
    if value is None or isinstance(value, dict):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = json.loads(value)
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _normalize_facility_payload(facility: dict) -> dict:
    if "source_provenance" not in facility and "conflict_details" not in facility:
        return facility
    normalized = dict(facility)
    for json_field in ("source_provenance", "conflict_details"):
        if json_field in normalized:
            normalized[json_field] = _decode_json_object(normalized[json_field])
    return normalized


def _missing_inspection(place_id: str) -> dict:
    return {
        "place_id": place_id, "status": "unavailable", "match_status": "unmatched",
        "source": _INSPECTION_SOURCE, "disclaimer": INSPECTION_DISCLAIMER,
        "message": "The inspection snapshot is unavailable.", "latest_inspection": None,
    }


def _snapshot_store(request: Request) -> SnapshotStore:
    return request.app.state.snapshots


Store = Annotated[SnapshotStore, Depends(_snapshot_store)]


def create_app(
    snapshot_loader: Callable[[], SnapshotStore] = load_snapshots,
    *,
    frontend_dir: Path | None = None,
    demo: bool = False,
) -> FastAPI:
    """Create an API backed by a cached snapshot loader, injectable for offline tests."""

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.snapshots = snapshot_loader()
        yield

    application = FastAPI(title="SeattleAsianLife", version="1.0.0", lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:4173",
            "http://localhost:4173",
        ],
        allow_methods=["GET"],
        allow_headers=["Accept"],
    )

    @application.exception_handler(ApiError)
    async def handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        details = [{"field": exc.field, "reason": str(exc)}] if exc.field else None
        return _error_response(exc.status, exc.code, str(exc), details)

    @application.exception_handler(RequestValidationError)
    async def handle_query_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"field": str(error["loc"][-1]), "reason": error["type"]}
            for error in exc.errors()
        ]
        return _error_response(
            422, "INVALID_QUERY_PARAMETERS", "Invalid request parameters.", details,
        )

    @application.exception_handler(ResponseValidationError)
    async def handle_upstream_error(
        _request: Request, _exc: ResponseValidationError,
    ) -> JSONResponse:
        return _error_response(
            503, "INVALID_SOURCE_DATA", "The source response could not be validated.",
        )

    unavailable = {503: {"model": ErrorEnvelope, "description": "Unavailable or invalid source"}}
    unknown_place = {**unavailable, 404: {"model": ErrorEnvelope, "description": "Unknown place"}}
    invalid_query = {422: {"model": ErrorEnvelope, "description": "Invalid parameters"}}

    @application.post("/api/v1/search-suggestion")
    def search_suggestion(body: ai_search.Question) -> ai_search.Suggestion:
        if demo:
            raise HTTPException(503, "AI search is disabled in demo mode.")
        return ai_search.suggest(body)

    @application.get(
        "/api/v1/places", response_model=PlaceSearch, responses={**invalid_query, **unavailable},
    )
    def places(query: Annotated[PlaceQuery, Query()], store: Store) -> dict:
        lat, lon = query.origin_lat, query.origin_lon
        origin = (lat, lon) if lat is not None and lon is not None else None
        if (lat is None) != (lon is None):
            raise ApiError(
                422, "INVALID_QUERY_PARAMETERS", "Provide both origin coordinates.",
                field="origin_lon" if lon is None else "origin_lat",
            )
        if query.max_distance_m is not None and origin is None:
            raise ApiError(
                422, "INVALID_QUERY_PARAMETERS", "A distance filter requires an origin.",
                field="max_distance_m",
            )
        result = search_places(
            _places(store), keyword=query.keyword, category=query.category, cuisine=query.cuisine,
            max_price=query.max_price, origin=origin, max_distance_m=query.max_distance_m,
        )
        if result["status"] in ("error", "invalid_origin"):
            raise _unloaded_places()
        page = result["places"][query.offset:query.offset + query.limit]
        return {
            **result, "status": "results" if page else "empty", "places": page,
            "returned_count": len(page), "limit": query.limit, "offset": query.offset,
        }

    @application.get(
        "/api/v1/places/{place_id}", response_model=PlaceDetail, responses=unknown_place,
    )
    def detail(place_id: str, store: Store) -> dict:
        place = _lookup_place(store, place_id)
        inspection = store.inspections.latest(place_id) if store.inspections else (
            _missing_inspection(place_id)
        )
        inspection = {key: value for key, value in inspection.items() if key != "error_detail"}
        return {
            "place": place, "inspection_summary": inspection,
            "missing_fields": [key for key in _DETAIL_FIELDS if place.get(key) is None],
        }

    @application.get(
        "/api/v1/places/{place_id}/inspections",
        response_model=InspectionHistory, responses=unknown_place,
    )
    def inspections(place_id: str, store: Store) -> dict:
        _lookup_place(store, place_id)
        if store.inspections:
            history = dict(store.inspections.history(place_id))
            history.pop("error_detail", None)
            events = history["inspections"]
            return {**history, "latest_inspection": events[0] if events else None}
        return {**_missing_inspection(place_id), "inspections": []}

    @application.get(
        "/api/v1/places/{place_id}/accessibility",
        response_model=Accessibility,
        response_model_exclude_unset=True,
        responses={**invalid_query, **unknown_place},
    )
    def accessibility(
        place_id: str, query: Annotated[AccessibilityQuery, Query()], store: Store,
    ) -> dict:
        place = _lookup_place(store, place_id)
        result = get_destination_accessibility(
            place_id, (place.get("latitude"), place.get("longitude")), store.facilities,
            mode=query.mode, radius_m=query.radius_m, source_statuses=store.source_availability,
        )
        result["transit_stops"] = [
            _normalize_facility_payload(facility) for facility in result["transit_stops"]
        ]
        result["bicycle_parking"] = [
            _normalize_facility_payload(facility) for facility in result["bicycle_parking"]
        ]
        eligible_parking = []
        for facility in result["car_parking"]:
            access = facility.get("access_status")
            verification = facility.get("verification_status")
            if access in ("private", "prohibited"):
                continue
            if not query.include_restricted_parking and access in ("customers", "permit"):
                continue
            is_unverified = (
                facility["facility_type"] == "offstreet_parking_unknown"
                or not access
                or access == "unknown"
                or not verification
                or verification in ("unverified", "conflict_flagged")
            )
            if facility["facility_type"] == "street_parking":
                # Older clients requested curb rules via the combined opt-in.
                curb = query.include_street_parking
                if not (query.include_unverified_parking if curb is None else curb):
                    continue
            elif is_unverified and not query.include_unverified_parking:
                continue
            eligible_parking.append(_normalize_facility_payload(facility))

        original_parking_count = len(result["car_parking"])
        result["car_parking"] = eligible_parking
        if len(eligible_parking) != original_parking_count:
            if eligible_parking:
                parking_message = None
            elif query.include_unverified_parking:
                parking_message = "No eligible nearby car parking matches the current filters."
            else:
                parking_message = "Unverified or legacy parking requires opt-in."
            if parking := result.get("source_availability", {}).get("car_parking"):
                parking.update(
                    status="available" if eligible_parking else "empty",
                    nearby_count=len(eligible_parking),
                    message=parking_message,
                )
            if not (result["transit_stops"] or result["bicycle_parking"] or eligible_parking):
                result.update(status="empty", message="No eligible nearby facilities.")
            elif not (result["bicycle_parking"] or eligible_parking) and isinstance(
                result.get("message"), str
            ):
                cleaned = result["message"].replace(_STATIC_NOTICE, "").strip()
                if cleaned:
                    result["message"] = cleaned
                else:
                    result.pop("message", None)
        return dict(result)

    @application.get("/api/v1/health", response_model=Health)
    def health(store: Store) -> Health:
        source_error = any(dataset.status == "error" for dataset in store.datasets.values())
        return Health(
            status="degraded" if store.places is None or source_error else "ok",
            package_version=__version__,
        )

    @application.get("/api/v1/data-status", response_model=DataStatus)
    def data_status(store: Store) -> DataStatus:
        sources = [
            store.datasets.get(key) or Dataset(source_key=key, label=label, status="not_loaded")
            for key, label in DATASET_LABELS.items()
        ]
        loaded = sum(source.status == "loaded" for source in sources)
        return DataStatus(
            status="ready" if loaded == len(sources) else "partial" if loaded else "unavailable",
            sources=sources, generated_at=datetime.now(timezone.utc).isoformat(),
            caveat="Snapshot metadata describes source data and may omit unknown timestamps.",
        )

    dist_dir = frontend_dir or Path(__file__).resolve().parents[3] / "frontend" / "dist"
    index_file = dist_dir / "index.html"
    if index_file.is_file():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            application.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

        @application.get("/", include_in_schema=False)
        def serve_spa_index() -> HTMLResponse:
            mode = "demo" if demo else "snapshot"
            ai = "examples" if demo else ai_search.provider()
            html = index_file.read_text(encoding="utf-8").replace(
                '<div id="root">', f'<div id="root" data-sal-mode="{mode}" data-ai="{ai}">'
            )
            return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    return application


app = create_app()
