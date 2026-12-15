"""Unified CLI for validating snapshots, reporting coverage, and launching services."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from .api.dependencies import SnapshotStore, load_snapshots, missing_datasets
from .mcp_server import SeattleAsianLifeMcpServer
from .models import DataLoadError

DEFAULT_PLACES_MANIFEST = Path("data/processed/places/places.manifest.json")
DEFAULT_FACILITIES_CSV = Path("data/processed/transportation/facilities_v2.csv")
DEFAULT_INSPECTIONS_CSV = Path("data/processed/inspections/inspections_clean.csv")
DEFAULT_MATCHES_CSV = Path("data/processed/inspections/matches.csv")


def build_snapshot_settings(
    *,
    places_manifest: str | None = None,
    facilities_csv: str | None = None,
    inspections_csv: str | None = None,
    matches_csv: str | None = None,
) -> dict[str, str]:
    """Build environment-compatible snapshot path mapping using existing `data/processed/` defaults.

    Args:
        places_manifest: Optional explicit places manifest file path.
        facilities_csv: Optional explicit transportation facilities CSV path.
        inspections_csv: Optional explicit cleaned inspections CSV path.
        matches_csv: Optional explicit inspection matches CSV path.

    Returns:
        Dictionary keyed by `SEATTLEASIANLIFE_*` variable names for `load_snapshots`.
    """
    settings = dict(os.environ)
    pairs = [
        ("SEATTLEASIANLIFE_PLACES_MANIFEST", places_manifest, DEFAULT_PLACES_MANIFEST),
        ("SEATTLEASIANLIFE_FACILITIES_CSV", facilities_csv, DEFAULT_FACILITIES_CSV),
        ("SEATTLEASIANLIFE_INSPECTIONS_CSV", inspections_csv, DEFAULT_INSPECTIONS_CSV),
        ("SEATTLEASIANLIFE_MATCHES_CSV", matches_csv, DEFAULT_MATCHES_CSV),
    ]
    bundle = "SEATTLEASIANLIFE_LIVE_BUNDLE"
    if any(explicit is not None for _, explicit, _ in pairs):
        settings.pop(bundle, None)
    elif bundle in settings:
        return settings
    elif not any(key in settings for key, _, _ in pairs) and (
        Path("data/processed/live/report.json").is_file()
    ):
        settings[bundle] = "data/processed/live"
        return settings
    for env_key, explicit, default_path in pairs:
        if explicit is not None:
            settings[env_key] = explicit
        elif env_key not in settings and default_path.is_file():
            settings[env_key] = str(default_path)
    return settings


def _maybe_load_openrouter_env(env_path: Path = Path(".env")) -> bool:
    """Load `OPENROUTER_API_KEY` from an encrypted `.env` file when unset."""
    if os.environ.get("OPENROUTER_API_KEY", "").strip() or not env_path.is_file():
        return False
    try:
        from .credentials import load_key

        os.environ["OPENROUTER_API_KEY"] = load_key(env_path)
    except (ImportError, OSError, RuntimeError, ValueError):
        return False
    return True


def summarize_store_coverage(store: SnapshotStore) -> dict[str, Any]:
    """Compute structured dataset readiness and field completeness metrics for a `SnapshotStore`.

    Args:
        store: Loaded `SnapshotStore` containing places, facilities, and inspections.

    Returns:
        JSON-serializable dictionary detailing loaded datasets and field counts.
    """
    server = SeattleAsianLifeMcpServer(store)
    summary = server.call_tool("get_dataset_coverage_summary", {})
    if store.places is not None:
        places = store.places
        summary["places_with_address"] = int(places["address"].notna().sum())
        summary["places_with_website"] = int(places["website"].notna().sum())
        summary["categories"] = {
            str(k): int(v) for k, v in places["category"].value_counts(dropna=False).items()
        }
        if "menu_sample" in places:
            from datetime import date, timedelta

            from .menu_prices import MAX_AGE_DAYS

            expirations = [
                date.fromisoformat(sample["verified_at"]) + timedelta(days=MAX_AGE_DAYS + 1)
                for sample in places.menu_sample if isinstance(sample, dict)
            ]
            if expirations:
                summary["first_menu_expiry"] = min(expirations).isoformat()
                summary["menu_items_expiring_within_14_days"] = sum(
                    expiry <= date.today() + timedelta(days=14) for expiry in expirations
                )
    return summary


def run_cli(argv: list[str] | None = None) -> int:
    """Parse CLI subcommands (`coverage`, `validate`, `serve`, `mcp`) and return exit code.

    Args:
        argv: Optional list of CLI argument strings; defaults to `sys.argv[1:]`.

    Returns:
        Zero on success, non-zero exit status on validation failures.
    """
    parser = argparse.ArgumentParser(
        prog="python -m SeattleAsianLife.cli",
        description="Unified operations CLI for SeattleAsianLife snapshots, API, and MCP.",
    )
    parser.add_argument("--places-manifest", default=None)
    parser.add_argument("--facilities-csv", default=None)
    parser.add_argument("--inspections-csv", default=None)
    parser.add_argument("--matches-csv", default=None)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("coverage", help="Print dataset coverage and field completeness report.")
    validate = sub.add_parser("validate", help="Validate snapshot checksums and schemas.")
    validate.add_argument("--require-ready", action="store_true", help="Require all eight sources.")
    serve_parser = sub.add_parser("serve", help="Start FastAPI + SPA server.")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8000)
    menu = sub.add_parser("menu-review", help="Inspect local menu HTML for JSON-LD samples.")
    menu.add_argument("html", type=Path)
    menu.add_argument("--url", required=True)
    sub.add_parser("alias-review", help="List possible branch aliases for manual verification.")
    sub.add_parser("mcp", help="Start the read-only stdio MCP server.")

    args = parser.parse_args(argv)
    if args.command == "menu-review":
        from .menu_pricing import extract_menu_prices_from_html

        try:
            proposal = extract_menu_prices_from_html(
                args.html.read_text(encoding="utf-8"), source_url=args.url,
            )
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        print(json.dumps(proposal.to_dict(), indent=2, ensure_ascii=False))
        return 0

    settings = build_snapshot_settings(
        places_manifest=args.places_manifest,
        facilities_csv=args.facilities_csv,
        inspections_csv=args.inspections_csv,
        matches_csv=args.matches_csv,
    )

    try:
        store = load_snapshots(settings)
    except DataLoadError as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False))
        return 1

    if args.command == "alias-review":
        from .api.dependencies import _canonical_csv
        from .matching import suggest_branch_aliases
        from .models import INSPECTIONS_COLUMNS, INSPECTIONS_DTYPES, MATCHES_COLUMNS, MATCHES_DTYPES

        if store.places is None or store.inspections is None:
            parser.error("Alias review requires places, inspections and matches")
        bundle = settings.get("SEATTLEASIANLIFE_LIVE_BUNDLE")
        paths = (
            (Path(bundle) / "inspections.csv", Path(bundle) / "matches.csv")
            if bundle else (settings["SEATTLEASIANLIFE_INSPECTIONS_CSV"],
                            settings["SEATTLEASIANLIFE_MATCHES_CSV"])
        )
        inspections = _canonical_csv(str(paths[0]), INSPECTIONS_DTYPES, INSPECTIONS_COLUMNS)
        matches = _canonical_csv(str(paths[1]), MATCHES_DTYPES, MATCHES_COLUMNS)
        proposals = suggest_branch_aliases(store.places, inspections, matches)
        print(json.dumps({"pending_review": proposals}, indent=2, ensure_ascii=False))
        return 0

    if args.command == "coverage":
        print(json.dumps(summarize_store_coverage(store), indent=2, ensure_ascii=False))
        return 0

    if args.command == "validate":
        dataset_states = {
            key: ds.status for key, ds in store.datasets.items()
        }
        has_places = store.places is not None and not store.places.empty
        errors = [
            key for key, ds in store.datasets.items() if ds.status == "error"
        ]
        missing = missing_datasets(store)
        ok = has_places and not errors and not (args.require_ready and missing)
        print(
            json.dumps(
                {
                    "status": "valid" if ok else "invalid",
                    "places_loaded": len(store.places) if store.places is not None else 0,
                    "ready": not missing,
                    "missing": missing,
                    "datasets": dataset_states,
                    "errors": errors,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0 if ok else 1

    if args.command == "mcp":
        SeattleAsianLifeMcpServer(store).serve_stdio()
        return 0

    if args.command == "serve":  # pragma: no cover
        import uvicorn

        from .api.app import create_app

        _maybe_load_openrouter_env()
        uvicorn.run(create_app(lambda: store), host=args.host, port=args.port, access_log=False)
        return 0

    return 1  # pragma: no cover


if __name__ == "__main__":
    raise SystemExit(run_cli())
