"""Zero-dependency local web server for the support copilot."""

from __future__ import annotations

import json
import os
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .core import ROOT
from .gemini_client import GeminiServiceError
from .service import CopilotService

STATIC = ROOT / "static"
FILES = {
    "/": (STATIC / "index.html", "text/html; charset=utf-8"),
    "/app.js": (STATIC / "app.js", "text/javascript; charset=utf-8"),
    "/style.css": (STATIC / "style.css", "text/css; charset=utf-8"),
    "/favicon.svg": (STATIC / "favicon.svg", "image/svg+xml"),
}
SERVICE = CopilotService()
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def _json(self, status: int, data: dict) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/health":
            self._json(200, {"status": "ok", "articles": len(SERVICE.articles)})
            return
        item = FILES.get(path)
        if item is None:
            self._json(404, {"error": "Not found"})
            return
        file_path, content_type = item
        body = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/api/analyze":
            self._json(404, {"error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 10000:
                raise ValueError("Request body must be under 10 KB")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON object")
            ticket = payload.get("ticket", "")
            if not isinstance(ticket, str):
                raise ValueError("Ticket must be text")
            with LOCK:
                result = SERVICE.analyze(ticket)
            self._json(200, result)
        except (ValueError, json.JSONDecodeError) as exc:
            self._json(422, {"error": str(exc)})
        except (GeminiServiceError, RuntimeError) as exc:
            self._json(503, {"error": str(exc)})
        except Exception:
            self._json(500, {"error": "Unexpected server error. Check the terminal for details."})
            traceback.print_exc()


def main() -> None:
    host = os.getenv("COPILOT_HOST", "127.0.0.1")
    port = int(os.getenv("COPILOT_PORT", "8765"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"NexaDesk Support Ticket Copilot: http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
