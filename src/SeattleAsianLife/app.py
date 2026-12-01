"""Launch the local Seattle Asian Life guide in a browser."""

import platform
import shutil
import subprocess
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from .discovery import export_preview


def open_guide(url):
    """Use the Windows default browser on WSL, or the native browser elsewhere."""
    if "microsoft" in platform.release().lower() and shutil.which("rundll32.exe"):
        subprocess.Popen(["rundll32.exe", "url.dll,FileProtocolHandler", url])
    else:
        webbrowser.open_new_tab(url)


def main():
    """Serve the generated guide on a free loopback port until interrupted."""
    with TemporaryDirectory() as directory:
        export_preview(Path(directory) / "index.html")
        handler = partial(SimpleHTTPRequestHandler, directory=directory)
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
