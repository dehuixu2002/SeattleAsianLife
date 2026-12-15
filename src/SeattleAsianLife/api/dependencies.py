"""Load a local snapshot store once at application startup."""

import json
import logging
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from os import environ
from pathlib import Path

import pandas as pd

from SeattleAsianLife.menu_prices import apply_menu_prices
from SeattleAsianLife.models import (
    INSPECTIONS_COLUMNS,
    INSPECTIONS_DTYPES,
    MATCHES_COLUMNS,
    MATCHES_DTYPES,
    PLACES_COLUMNS,
    PLACES_DTYPES,
    DataLoadError,
    InspectionHistoryResult,
    InspectionSummary,
    validate_required_columns,
)
from SeattleAsianLife.place_snapshots import load_place_snapshot, sha256_file
from SeattleAsianLife.transportation_data import (
    clean_transportation_facilities,
    load_transportation_facilities,
)

from .schemas import Dataset, DatasetKey

_LOGGER = logging.getLogger(__name__)
_BUNDLE_PLACES = "places/places.manifest.json"
_BUNDLE_CSVS = ("facilities.csv", "inspections.csv", "matches.csv")

DATASET_LABELS: dict[DatasetKey, str] = {
    "places": "Places",
    "inspections": "King County inspections",
    "metro_gtfs": "King County Metro",
    "sound_transit_gtfs": "Sound Transit",
    "seattle_bike": "Seattle bike parking",
    "seattle_offstreet": "Seattle off-street parking",
    "seattle_street": "Seattle street parking",
    "osm_parking": "OpenStreetMap parking",
}

FACILITY_DATASET_KEYS: tuple[DatasetKey, ...] = (
    "metro_gtfs", "sound_transit_gtfs", "seattle_bike", "seattle_offstreet",
    "seattle_street", "osm_parking",
)
SEATTLE_FACILITY_DATASETS: dict[str, DatasetKey] = {
    "bicycle_rack": "seattle_bike",
    "car_parking_lot": "seattle_offstreet",
    "parking_garage": "seattle_offstreet",
    "offstreet_parking_unknown": "seattle_offstreet",
    "street_parking": "seattle_street",
}


@dataclass(frozen=True)
class InspectionReader:
    """Read-only lookup callbacks for inspection history and latest summary by place ID."""

    history: Callable[[str], InspectionHistoryResult]
    latest: Callable[[str], InspectionSummary]


@dataclass
class SnapshotStore:
    """In-memory snapshot state loaded at FastAPI startup for search and detail endpoints."""

    places: pd.DataFrame | None = None
    facilities: pd.DataFrame | None = None
    inspections: InspectionReader | None = None
    source_availability: dict[str, str | dict[str, str]] = field(default_factory=dict)
    datasets: dict[DatasetKey, Dataset] = field(default_factory=dict)
    collections: dict[str, str] = field(default_factory=dict)


def missing_datasets(store: SnapshotStore) -> list[str]:
    """List the sources a full deployment still needs."""
    return [
        name for name in DATASET_LABELS
        if name not in store.datasets or store.datasets[name].status != "loaded"
        or not store.datasets[name].record_count
    ]


def _canonical_csv(path: str, dtypes: dict[str, str], columns: tuple[str, ...]) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype=dtypes, keep_default_na=False, na_values=[""])
    validate_required_columns(frame, columns, "API snapshot")
    return frame


def _load_inspections(store: SnapshotStore, records: str, links: str) -> None:
    # This optional module is supplied by the inspections workstream (#36).
    try:
        from SeattleAsianLife.inspections import get_inspection_history, get_latest_inspection
    except ModuleNotFoundError as exc:
        if exc.name != "SeattleAsianLife.inspections":
            raise
        store.datasets["inspections"] = Dataset(
            source_key="inspections", label=DATASET_LABELS["inspections"], status="not_loaded",
            note="Inspection query functions are pending integration.",
        )
        return

    inspections = _canonical_csv(records, INSPECTIONS_DTYPES, INSPECTIONS_COLUMNS)
    matches = _canonical_csv(links, MATCHES_DTYPES, MATCHES_COLUMNS)
    store.inspections = InspectionReader(
        history=lambda place_id: get_inspection_history(place_id, inspections, matches),
        latest=lambda place_id: get_latest_inspection(place_id, inspections, matches),
    )
    store.datasets["inspections"] = Dataset(
        source_key="inspections", label=DATASET_LABELS["inspections"], status="loaded",
        record_count=len(inspections),
    )


def _facility_dataset(source: str, facility_type: str) -> str | None:
    source = source.strip().casefold()
    if source == "king county metro":
        return "metro_gtfs"
    if source == "sound transit":
        return "sound_transit_gtfs"
    if source in {"city of seattle", "city of seattle / sdot"}:
        return SEATTLE_FACILITY_DATASETS.get(facility_type)
    if source == "openstreetmap":
        if facility_type == "bicycle_rack":
            return "osm_bike"
        if facility_type in SEATTLE_FACILITY_DATASETS:
            return "osm_parking"
    return None


def _load_facilities(store: SnapshotStore, path: str) -> None:
    try:
        raw, _ = load_transportation_facilities(path, "normalized_csv")
        store.facilities, _ = clean_transportation_facilities(raw, include_parking_v2=True)
    except (DataLoadError, OSError, ValueError, OverflowError) as exc:
        store.source_availability = {
            key: "error" for key in ("transit", "bicycle_parking", "car_parking")
        }
        # This one configured CSV is the input for every transportation dataset.
        for key in FACILITY_DATASET_KEYS:
            store.datasets[key] = Dataset(
                source_key=key, label=DATASET_LABELS[key], status="error",
                note=f"Shared transportation CSV failed to load ({type(exc).__name__}).",
            )
        return

    counts = Counter(
        _facility_dataset(source, kind)
        for source, kind in store.facilities[["source", "facility_type"]].itertuples(
            index=False, name=None,
        )
    )
    for key in FACILITY_DATASET_KEYS:
        if counts[key]:
            store.datasets[key] = Dataset(
                source_key=key, label=DATASET_LABELS[key], status="loaded",
                record_count=counts[key],
            )
    if osm_bike_count := counts["osm_bike"]:
        noun = "record" if osm_bike_count == 1 else "records"
        if counts["seattle_bike"]:
            store.datasets["seattle_bike"] = Dataset(
                source_key="seattle_bike",
                label=DATASET_LABELS["seattle_bike"],
                status="loaded",
                record_count=counts["seattle_bike"],
                note=(
                    f"OpenStreetMap bicycle rack fallback also loaded "
                    f"({osm_bike_count} {noun})."
                ),
            )
        else:
            store.datasets["seattle_bike"] = Dataset(
                source_key="seattle_bike",
                label=DATASET_LABELS["seattle_bike"],
                status="not_loaded",
                note=(
                    f"Seattle bike parking is not loaded; {osm_bike_count} "
                    f"OpenStreetMap bicycle rack fallback {noun} loaded."
                ),
            )


def _read_bundle_report(report_path: Path, configured: dict[str, str | None]) -> dict:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if not all(
        path and sha256_file(path) == report["sha256"][name]
        for name, path in configured.items()
    ):
        raise DataLoadError("Bundle artifact checksum does not match")
    return report


def _apply_bundle_metadata(store: SnapshotStore, report: dict) -> None:
    try:
        sources = report["transportation"]
        updates = {
            key: Dataset.model_validate({
                **store.datasets[key].model_dump(),
                "last_updated": sources[key].get("snapshot_timestamp"),
                "retrieved_at": sources[key].get("retrieved_at"),
                "license": sources[key].get("license"),
                "attribution": sources[key].get("attribution"),
            })
            for key in FACILITY_DATASET_KEYS
            if key in sources and key in store.datasets and store.datasets[key].status == "loaded"
        }
        inspections = store.datasets.get("inspections")
        inspection_source = report["inspections"]
        last_event = inspection_source.get("latest_event_date")
        if inspections and inspections.status == "loaded":
            updates["inspections"] = Dataset.model_validate({
                **inspections.model_dump(),
                "license": inspection_source.get("license"),
                "attribution": inspection_source.get("attribution"),
                "note": (
                    f"Latest inspection date in this snapshot: {last_event}."
                    if isinstance(last_event, str) else None
                ),
            })
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        _LOGGER.warning("Ignoring live snapshot metadata (%s).", type(exc).__name__)
        return
    store.datasets.update(updates)


def load_snapshots(settings: dict[str, str] | None = None) -> SnapshotStore:
    """Read configured canonical local files without downloading data."""
    settings = dict(environ) if settings is None else settings
    manifest_path = settings.get("SEATTLEASIANLIFE_PLACES_MANIFEST")
    configured = {
        "facilities.csv": settings.get("SEATTLEASIANLIFE_FACILITIES_CSV"),
        "inspections.csv": settings.get("SEATTLEASIANLIFE_INSPECTIONS_CSV"),
        "matches.csv": settings.get("SEATTLEASIANLIFE_MATCHES_CSV"),
    }
    report = None
    if bundle_path := settings.get("SEATTLEASIANLIFE_LIVE_BUNDLE"):
        bundle = Path(bundle_path)
        configured = {name: str(bundle / name) for name in _BUNDLE_CSVS}
        manifest_path = str(bundle / _BUNDLE_PLACES)
        try:
            report = _read_bundle_report(
                bundle / "report.json", {**configured, _BUNDLE_PLACES: manifest_path},
            )
        except (DataLoadError, OSError, ValueError, KeyError, TypeError) as exc:
            raise DataLoadError(f"Cannot start with live bundle {bundle}: {exc}") from exc
    elif report_path := settings.get("SEATTLEASIANLIFE_DATA_REPORT"):
        try:
            report = _read_bundle_report(Path(report_path), configured)
        except (DataLoadError, OSError, ValueError, KeyError, TypeError) as exc:
            _LOGGER.warning("Ignoring live snapshot metadata (%s).", type(exc).__name__)

    store = SnapshotStore()
    if manifest_path:
        try:
            loaded_places, manifest = load_place_snapshot(
                manifest_path, allow_runtime=bool(bundle_path),
            )
            collections = manifest.get("collections", {})
            if not isinstance(collections, dict) or not all(
                isinstance(value, str) for value in collections.values()
            ):
                raise DataLoadError("Invalid collections in place manifest")
            store.places = apply_menu_prices(loaded_places, manifest.get("menu_prices", {}))
            store.collections = collections
            snapshot_meta = manifest.get("source_snapshot")
            last_updated = (
                snapshot_meta.get("snapshot_timestamp")
                if isinstance(snapshot_meta, dict)
                else None
            )
            store.datasets["places"] = Dataset(
                source_key="places",
                label=DATASET_LABELS["places"],
                status="loaded",
                record_count=len(store.places),
                last_updated=last_updated,
                retrieved_at=manifest.get("retrieved_at"),
                license=manifest.get("license"),
                attribution=manifest.get("attribution"),
            )
        except (DataLoadError, OSError, ValueError, TypeError) as exc:
            if bundle_path:
                raise DataLoadError(
                    f"Cannot load places in live bundle {bundle_path}: {exc}"
                ) from exc
            store.datasets["places"] = Dataset(
                source_key="places",
                label=DATASET_LABELS["places"],
                status="error",
                note=f"Place manifest failed to load ({type(exc).__name__}).",
            )
    elif path := settings.get("SEATTLEASIANLIFE_PLACES_CSV"):
        try:
            store.places = _canonical_csv(path, PLACES_DTYPES, PLACES_COLUMNS)
            store.datasets["places"] = Dataset(
                source_key="places", label=DATASET_LABELS["places"], status="loaded",
                record_count=len(store.places),
            )
        except (DataLoadError, OSError, ValueError) as exc:
            store.datasets["places"] = Dataset(
                source_key="places", label=DATASET_LABELS["places"], status="error",
                note=f"Canonical places CSV failed to load ({type(exc).__name__}).",
            )
    if path := configured["facilities.csv"]:
        _load_facilities(store, path)

    records = configured["inspections.csv"]
    links = configured["matches.csv"]
    if records and links:
        try:
            _load_inspections(store, records, links)
        except (DataLoadError, OSError, ValueError):
            store.datasets["inspections"] = Dataset(
                source_key="inspections", label=DATASET_LABELS["inspections"], status="error",
                note="The canonical inspection or match snapshot failed to load.",
            )
    if bundle_path and (store.facilities is None or store.inspections is None):
        raise DataLoadError(
            f"Could not load facilities or inspections in live bundle {bundle_path}"
        )
    if report is not None:
        _apply_bundle_metadata(store, report)
    return store
