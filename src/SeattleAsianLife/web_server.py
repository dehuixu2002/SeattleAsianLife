"""Launch the local Seattle Asian Life guide in a browser."""

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import threading
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

import pandas as pd

from .guide_export import export_preview, load_places
from .models import PLACES_COLUMNS, DataLoadError
from .place_snapshots import load_place_snapshot
from .search import search_places


class GuideHandler(SimpleHTTPRequestHandler):
    """Serve the guide and route filters to the shared place-search module."""

    def __init__(self, *args, catalog, **kwargs):
        self.catalog = catalog
        super().__init__(*args, **kwargs)

    def log_message(self, format, *args):
        """Suppress the legacy handler's request lines, including search and location."""

    def do_GET(self):
        """Route `/api/search` queries to `search_places` and serve static assets."""
        request = urlsplit(self.path)
        if request.path != "/api/search":
            return super().do_GET()
        filters = dict(parse_qs(request.query))
        try:
            origin = (47.6553, -122.3035)
            if "lat" in filters or "lon" in filters:
                if not {"lat", "lon"} <= filters.keys():
                    self.send_error(400, "Both origin coordinates are required")
                    return
                origin = (float(filters["lat"][0]), float(filters["lon"][0]))
            result = search_places(
                self.catalog,
                keyword=filters.get("keyword", [None])[0],
                cuisine=filters.get("cuisine", [None])[0],
                category=filters.get("category", [None])[0],
                max_price=float(filters["budget"][0]) if "budget" in filters else None,
                origin=origin,
                max_distance_m=float(filters["radius"][0]) if "radius" in filters else None,
            )
        except ValueError:
            self.send_error(400, "Invalid numeric filter")
            return
        body = json.dumps(result, allow_nan=False).encode()
        self.send_response(200 if result["status"] in ("results", "empty") else 400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)



def open_guide(url):
    """Use the Windows default browser on WSL, or the native browser elsewhere."""
    if "microsoft" in platform.release().lower() and shutil.which("rundll32.exe"):
        subprocess.Popen(["rundll32.exe", "url.dll,FileProtocolHandler", url])
    else:
        webbrowser.open_new_tab(url)


def _run_legacy(args, parser):
    """Serve the original exported preview for offline compatibility."""
    snapshot = args.places_manifest
    if snapshot is None and not args.demo:
        for dataset in ("uw-places", "places"):
            candidate = Path("data/processed") / dataset / "places.manifest.json"
            if candidate.is_file():
                snapshot = candidate
                break
    manifest = None
    if snapshot is None:
        places = load_places()
        catalog = pd.DataFrame(places, columns=PLACES_COLUMNS)
        print("Using bundled demo data.", flush=True)
    else:
        try:
            catalog, manifest = load_place_snapshot(snapshot)
        except DataLoadError as exc:
            parser.error(str(exc))
        print(f"Using published place snapshot: {snapshot} ({len(catalog)} places).", flush=True)
        places = json.loads(catalog.to_json(orient="records"))
        for place in places:
            place.update(inspections=[], match_status="unavailable", nearby=None)
    with TemporaryDirectory() as directory:
        export_preview(Path(directory) / "index.html", places=places, live=True, manifest=manifest)
        handler = partial(GuideHandler, directory=directory, catalog=catalog)
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            url = f"http://localhost:{server.server_port}/"
            print(f"Seattle Asian Life: {url}\nPress Ctrl+C to stop.", flush=True)
            if not args.no_browser:
                _open_browser(url)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


def _open_browser(url):
    try:
        open_guide(url)
    except (OSError, webbrowser.Error):
        print("Open the address above in your browser.", flush=True)


def _snapshot_sources(args, root):
    sources = dict(os.environ)
    processed = root / "data" / "processed"
    current = processed / "live"
    if (not args.places_manifest and (current / "report.json").is_file()
            and not any(sources.get("SEATTLEASIANLIFE_" + suffix) for suffix in (
                "LIVE_BUNDLE", "PLACES_MANIFEST", "PLACES_CSV", "FACILITIES_CSV",
                "INSPECTIONS_CSV", "MATCHES_CSV", "DATA_REPORT",
            ))):
        sources["SEATTLEASIANLIFE_LIVE_BUNDLE"] = str(current)
    if args.places_manifest:
        sources.pop("SEATTLEASIANLIFE_LIVE_BUNDLE", None)
        sources["SEATTLEASIANLIFE_PLACES_MANIFEST"] = str(args.places_manifest.resolve())
    elif not (sources.get("SEATTLEASIANLIFE_LIVE_BUNDLE")
              or sources.get("SEATTLEASIANLIFE_PLACES_MANIFEST")
              or sources.get("SEATTLEASIANLIFE_PLACES_CSV")):
        for dataset in ("uw-places", "places"):
            candidate = processed / dataset / "places.manifest.json"
            if candidate.is_file():
                sources["SEATTLEASIANLIFE_PLACES_MANIFEST"] = str(candidate)
                break
    for variable, relative in (
        ("FACILITIES_CSV", "transportation/facilities_v2.csv"),
        ("FACILITIES_CSV", "transportation/facilities.csv"),
        ("INSPECTIONS_CSV", "inspections/inspections_clean.csv"),
        ("INSPECTIONS_CSV", "inspections/inspections.csv"),
        ("MATCHES_CSV", "inspections/matches.csv"),
    ):
        candidate = processed / relative
        if candidate.is_file():
            sources.setdefault("SEATTLEASIANLIFE_" + variable, str(candidate))
    return sources


def _run_integrated(args, parser):
    try:
        import uvicorn

        from .api.app import create_app
        from .api.dependencies import load_snapshots
    except ImportError as exc:
        parser.error(f"Install the API dependencies with python -m pip install -e '.[api]': {exc}")

    root = Path(__file__).resolve().parents[2]
    dist = args.frontend_dir.resolve() if args.frontend_dir else root / "frontend" / "dist"
    if not (dist / "index.html").is_file() or not (dist / "assets").is_dir():
        parser.error("Build the website first: npm --prefix frontend ci and "
                     "npm --prefix frontend run build")
    sources = _snapshot_sources(args, root)
    if args.demo:
        demo_dir = Path(__file__).resolve().parent / "demo"
        sources = {
            "SEATTLEASIANLIFE_" + suffix: str(demo_dir / filename)
            for suffix, filename in (
                ("PLACES_CSV", "places.csv"), ("FACILITIES_CSV", "facilities.csv"),
                ("INSPECTIONS_CSV", "inspections.csv"), ("MATCHES_CSV", "matches.csv"),
            )
        }
    elif not (sources.get("SEATTLEASIANLIFE_LIVE_BUNDLE")
              or sources.get("SEATTLEASIANLIFE_PLACES_MANIFEST")
              or sources.get("SEATTLEASIANLIFE_PLACES_CSV")):
        parser.error("No place snapshot found. Supply --places-manifest or use --demo.")

    try:
        store = load_snapshots(sources)
    except DataLoadError as exc:
        parser.error(str(exc))
    if store.places is None:
        parser.error(store.datasets["places"].note or "Could not load places.")
    application = create_app(lambda: store, frontend_dir=dist, demo=args.demo)
    config = uvicorn.Config(application, host="127.0.0.1", log_level="warning", access_log=False)
    server = uvicorn.Server(config)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/"

        def announce():
            """Print the bound loopback URL once Uvicorn starts and optionally open it."""
            while not server.started:
                if done.wait(0.05):
                    return
            print(f"Seattle Asian Life: {url} ({len(store.places)} places)", flush=True)
            print("Press Ctrl+C to stop.", flush=True)
            if not args.no_browser:
                _open_browser(url)

        done = threading.Event()
        notifier = threading.Thread(target=announce, daemon=True)
        notifier.start()
        try:
            server.run(sockets=[listener])
        except KeyboardInterrupt:
            pass
        finally:
            done.set()


def main():
    """Open the integrated guide on a local loopback port."""
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--places-manifest", type=Path, help="Use a published place snapshot")
    source.add_argument("--demo", action="store_true", help="Use the bundled demonstration data")
    parser.add_argument("--legacy", action="store_true", help="Open the original static preview")
    parser.add_argument("--no-browser", action="store_true", help="Print the URL only")
    parser.add_argument("--frontend-dir", type=Path, help="Override the built frontend directory")
    parser.add_argument("--encrypted-env", action="store_true", help="Use Keychain-backed .env")
    args = parser.parse_args()
    if args.encrypted_env and not (args.demo or args.legacy):
        from .credentials import load_key

        try:
            os.environ["OPENROUTER_API_KEY"] = load_key(Path(".env"))
        except Exception as exc:
            parser.error(f"Cannot unlock encrypted .env ({type(exc).__name__}).")
    if args.legacy:
        _run_legacy(args, parser)
    else:
        _run_integrated(args, parser)


if __name__ == "__main__":
    main()
