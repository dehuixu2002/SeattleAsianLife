"""Launch the local Seattle Asian Life guide in a browser."""

import argparse
import json
import platform
import shutil
import subprocess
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

    def do_GET(self):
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


def main():
    """Serve the generated guide on a free loopback port until interrupted."""
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--places-manifest", type=Path, help="Use a published place snapshot")
    source.add_argument("--demo", action="store_true", help="Use the bundled demonstration data")
    args = parser.parse_args()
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
            try:
                open_guide(url)
            except (OSError, webbrowser.Error):
                print("Open the address above in your browser.", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
