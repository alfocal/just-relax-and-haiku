#!/usr/bin/env python3
"""Serves the web on this computer and builds the catalog again every time the page is loaded."""

from __future__ import annotations

import argparse
import errno
import functools
import sys
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from build_site import ROOT, build_site

FIRST_PORT = 8000
PORT_TRIES = 20


class PreviewServer(ThreadingHTTPServer):
    # On macOS, reusing the address would share a port that another server already has.
    allow_reuse_address = False


class PreviewHandler(SimpleHTTPRequestHandler):
    building = threading.Lock()

    def __init__(self, *args: object, root: Path, **kwargs: object) -> None:
        self.root = root
        super().__init__(*args, directory=str(root / "web"), **kwargs)

    def do_GET(self) -> None:  # noqa: N802 (name set by http.server)
        if self.path.split("?")[0] == "/data.json":
            with self.building:
                problems = build_site(self.root)
            for problem in problems:
                print(problem, file=sys.stderr)
        super().do_GET()

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass


def create_server(root: Path) -> PreviewServer:
    handler = functools.partial(PreviewHandler, root=root)
    for port in range(FIRST_PORT, FIRST_PORT + PORT_TRIES):
        try:
            return PreviewServer(("127.0.0.1", port), handler)
        except OSError as error:
            if error.errno != errno.EADDRINUSE:
                raise
    raise SystemExit(f"No hay ningún puerto libre entre {FIRST_PORT} y {FIRST_PORT + PORT_TRIES - 1}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sirve la web en local y la regenera al recargar.")
    parser.add_argument("--sin-navegador", action="store_true", help="no abre el navegador al arrancar")
    parser.add_argument("--root", type=Path, default=ROOT, help="raíz del repositorio")
    args = parser.parse_args()
    server = create_server(args.root)
    url = f"http://localhost:{server.server_port}/"
    print(f"La web está en {url}\nRecarga la página para ver tus cambios. Pulsa Ctrl+C para parar.", flush=True)
    if not args.sin_navegador:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nHasta la próxima.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
