"""Servidor mock del servicio de licencias (respuestas fijas, sin backend).

Sirve los ejemplos de `SDK/mock/*.json` para desarrollar apps sin desplegar el
servicio real. Solo usa la libreria estandar.

Uso:
    python SDK/mock/mock_server.py            # http://127.0.0.1:8791
    python SDK/mock/mock_server.py --port 9000
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent


def _load(name: str) -> dict:
    return json.loads((HERE / name).read_text(encoding="utf-8"))


ROUTES = {
    "/api/v1/public-key": ("public-key.example.json", "GET"),
    "/api/v1/activate": ("activate.example.json", "POST"),
    "/api/v1/validate": ("validate.example.json", "POST"),
    "/api/v1/products": ("products.example.json", "GET"),
    "/api/v1/releases/latest": ("releases-latest.example.json", "GET"),
}


class MockHandler(BaseHTTPRequestHandler):
    def _send(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _route(self) -> None:
        path = urlparse(self.path).path
        entry = ROUTES.get(path)
        if entry is None:
            self._send({"error": {"code": "not_found", "message": f"Sin mock para {path}"}}, 404)
            return
        filename, _method = entry
        self._send(_load(filename))

    def do_GET(self):  # noqa: N802
        self._route()

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0) or 0)
        if length:
            self.rfile.read(length)
        self._route()

    def log_message(self, *args):  # silencio
        return


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor mock del servicio de licencias.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8791)
    args = parser.parse_args()
    server = HTTPServer((args.host, args.port), MockHandler)
    print(f"Mock license service en http://{args.host}:{args.port}/api/v1/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
