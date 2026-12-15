"""FastAPI application entry point and v1 routes."""

import logging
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
from SeattleAsianLife.ai_search import ModelClient, run_ai_search
from SeattleAsianLife.models import INSPECTION_DISCLAIMER, PlaceSearchRecord
from SeattleAsianLife.search import search_places

from . import ai_search
from .accessibility_service import (
    compute_place_accessibility,
    facility_source_marked_unavailable,
    filter_places_by_required_facility,
)
from .dependencies import DATASET_LABELS, SnapshotStore, load_snapshots, missing_datasets
from .privacy import RequestPolicy, StripQuery
from .schemas import (
    Accessibility,
    AccessibilityQuery,
    AiSearchRequest,
    AiSearchResponse,
    Dataset,
    DataStatus,
    ErrorEnvelope,
    Health,
    InspectionHistory,
    PlaceDetail,
    PlaceQuery,
    PlaceSearch,
    PlaceSearchBody,
)

_INSPECTION_SOURCE = "Public Health - Seattle & King County"
_DETAIL_FIELDS = (
    "cuisine", "address", "city", "zip_code", "latitude", "longitude",
    "price", "website", "opening_hours",
)


class ApiError(Exception):
    """Structured API error converted to a JSON error envelope response."""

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
    place = result["places"][0]
    if collection := store.collections.get(place["source_id"]):
        place["collection"] = collection
    return place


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
    ai_model_client: ModelClient | None = None,
) -> FastAPI:
    """Build the Seattle guide API and register its routes.

    Args:
        snapshot_loader (Callable[[], SnapshotStore]): Loads datasets once at startup.
        frontend_dir (Path | None): Built frontend directory; defaults to frontend/dist.
        demo (bool): Enable demo mode and disable live AI search.
        ai_model_client (ModelClient | None): Optional client for model-backed queries.

    Returns:
        FastAPI: Application that loads the snapshots and installs an access-log
        query filter at startup.
    """

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        """Initialize cached dataset snapshots and optional AI model client."""
        logger = logging.getLogger("uvicorn.access")
        if not any(isinstance(f, StripQuery) for f in logger.filters):
            logger.addFilter(StripQuery())
        application.state.snapshots = snapshot_loader()
        application.state.ai_model_client = ai_model_client
        yield

    application = FastAPI(title="SeattleAsianLife", version="1.0.0", lifespan=lifespan)
    application.middleware("http")(RequestPolicy().dispatch)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:4173",
            "http://localhost:4173",
        ],
        allow_methods=["GET", "POST"],
        allow_headers=["Accept", "Content-Type"],
    )

    @application.exception_handler(ApiError)
    async def handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        """Render typed API errors using the standard JSON error envelope."""
        details = [{"field": exc.field, "reason": str(exc)}] if exc.field else None
        return _error_response(exc.status, exc.code, str(exc), details)

    @application.exception_handler(RequestValidationError)
    async def handle_query_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        """Convert FastAPI request validation errors into a 422 JSON envelope."""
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
        """Return 503 when upstream snapshot rows violate strict response schemas."""
        return _error_response(
            503, "INVALID_SOURCE_DATA", "The source response could not be validated.",
        )

    unavailable = {503: {"model": ErrorEnvelope, "description": "Unavailable or invalid source"}}
    unknown_place = {**unavailable, 404: {"model": ErrorEnvelope, "description": "Unknown place"}}
    invalid_query = {422: {"model": ErrorEnvelope, "description": "Invalid parameters"}}

    @application.post("/api/v1/search-suggestion")
    def search_suggestion(body: ai_search.Question) -> ai_search.Suggestion:
        """Classify a short place query via OpenRouter when enabled outside demo mode.

        Args:
            body: Sanitized natural-language search question.

        Returns:
            Suggestion mapping the inferred intent to category, cuisine, and UW proximity.

        Raises:
            HTTPException: If running in demo mode or OpenRouter is unavailable.
        """
        if demo:
            raise HTTPException(503, "AI search is disabled in demo mode.")
        return ai_search.suggest(body)

    @application.get(
        "/api/v1/places", response_model=PlaceSearch, responses={**invalid_query, **unavailable},
    )
    def places(query: Annotated[PlaceQuery, Query()], store: Store) -> dict:
        """Search Seattle Asian places with optional keyword, cuisine, budget, and radius."""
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
        frame = _places(store)
        if query.collection == "market":
            frame = frame[frame.category == "grocery"]
        elif query.collection in {"tea", "dessert"}:
            tokens = ({"bubble_tea", "boba", "matcha"} if query.collection == "tea"
                      else {"ice_cream", "dessert", "cake", "taiyaki"})
            tagged = frame.cuisine.fillna("").str.split(";").map(
                lambda parts: bool(tokens.intersection(parts))
            )
            frame = frame[tagged | frame.source_id.map(store.collections).eq(query.collection)]
        elif query.collection:
            frame = frame[frame.source_id.map(store.collections).eq(query.collection)]
        result = search_places(
            frame, keyword=query.keyword, category=query.category, cuisine=query.cuisine,
            max_price=query.max_price, origin=origin, max_distance_m=query.max_distance_m,
            open_now=query.open_now,
        )
        if result["status"] in ("error", "invalid_origin"):
            raise _unloaded_places()
        required = list(query.additional_facilities)
        if query.required_facility:
            required.insert(0, query.required_facility)
        if query.free_parking:
            required.append("verified_parking")
        if required and result["places"]:
            kinds = dict.fromkeys(required)
            # A zero-match radius check must not mask a later source failure.
            source_unavailable = any(
                facility_source_marked_unavailable(store, kind) for kind in kinds
            )
            filtered_places = [] if source_unavailable else result["places"]
            for kind in kinds:
                if not filtered_places:
                    break
                filtered_places, source_unavailable = filter_places_by_required_facility(
                    store,
                    filtered_places,
                    kind,
                    radius_m=query.facility_radius_m,
                    include_restricted_parking=query.include_restricted_parking,
                    free_parking=query.free_parking and kind == "verified_parking",
                )
            result["places"] = filtered_places
            result["total_count"] = len(filtered_places)
            if source_unavailable:
                result["message"] = (
                    "Nearby facility data is unavailable or failed validation; "
                    "cannot confirm matching facilities."
                )
        page = result["places"][query.offset:query.offset + query.limit]
        for record in page:
            if collection := store.collections.get(record["source_id"]):
                record["collection"] = collection
        if query.max_price is not None and frame.price.isna().all() and len(frame):
            result["message"] = "No prices are listed for these places. Try without a budget."
        return {
            **result, "status": "results" if page else "empty", "places": page,
            "returned_count": len(page), "limit": query.limit, "offset": query.offset,
        }

    @application.post("/api/v1/places/search", response_model=PlaceSearch)
    def private_search(query: PlaceSearchBody, store: Store) -> dict:
        """Accept keywords and origins in a JSON body outside the URL."""
        return places(query, store)

    @application.get(
        "/api/v1/places/{place_id}", response_model=PlaceDetail, responses=unknown_place,
    )
    def detail(place_id: str, store: Store) -> dict:
        """Return canonical place metadata and latest King County inspection summary."""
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
        """Return full food-safety inspection history and match status for a place."""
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
        """Return nearby transit stops, bicycle racks, and Parking V2-filtered car parking."""
        place = _lookup_place(store, place_id)
        return compute_place_accessibility(
            store,
            place,
            mode=query.mode,
            radius_m=query.radius_m,
            include_restricted_parking=query.include_restricted_parking,
            include_unverified_parking=query.include_unverified_parking,
            include_street_parking=query.include_street_parking,
            street_limit=query.street_limit, street_offset=query.street_offset,
        )

    @application.post(
        "/api/v1/ai-search",
        response_model=AiSearchResponse,
        responses=invalid_query,
    )
    def advanced_search(
        payload: AiSearchRequest, request: Request, store: Store,
    ) -> AiSearchResponse:
        """Run the bilingual AI search agent using local snapshots and bounded tool calls.

        Args:
            payload: Structured AI search query, sanitized origin flags, and draft filters.
            request: FastAPI request providing app-level model client injection.
            store: Loaded dataset snapshots in read-only memory.

        Returns:
            AiSearchResponse with validated filters, matched candidates, evidence, and trace.

        Raises:
            HTTPException: If invoked in demo mode or blocked by PII input checks.
        """
        if demo:
            raise HTTPException(503, "AI search is disabled in demo mode.")
        client: ModelClient | None = getattr(request.app.state, "ai_model_client", None)
        ai_search.check_text(payload.query)
        if payload.previous_filters:
            ai_search.check_text(payload.previous_filters.keyword or "")
            ai_search.check_text(payload.previous_filters.cuisine or "")
        return run_ai_search(store, payload, model_client=client)

    @application.get("/api/v1/ready")
    def ready(store: Store) -> JSONResponse:
        """Return 503 until all declared datasets have loaded with records."""
        missing = missing_datasets(store)
        return JSONResponse({"ready": not missing, "missing": missing}, 503 if missing else 200)

    @application.get("/api/v1/health", response_model=Health)
    def health(store: Store) -> Health:
        """Report service readiness and package version metadata."""
        source_error = any(dataset.status == "error" for dataset in store.datasets.values())
        return Health(
            status="degraded" if store.places is None or source_error else "ok",
            package_version=__version__,
        )

    @application.get("/api/v1/data-status", response_model=DataStatus)
    def data_status(store: Store) -> DataStatus:
        """Return load status, record counts, and provenance caveats per dataset source."""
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
            """Serve the compiled single-page React frontend entrypoint."""
            mode = "demo" if demo else "snapshot"
            ai = "examples" if demo else ai_search.provider()
            html = index_file.read_text(encoding="utf-8").replace(
                '<div id="root">', f'<div id="root" data-sal-mode="{mode}" data-ai="{ai}">'
            )
            return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    return application


app = create_app()
