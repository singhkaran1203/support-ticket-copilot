"""ASGI web app for the support ticket copilot."""

from __future__ import annotations

import json
import os
import threading
import time
from collections import deque

import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .core import ROOT
from .service import CopilotService

SERVICE = CopilotService()
ANALYZE_LOCK = threading.Lock()
MAX_REQUEST_BYTES = 10_000


class HourlyLimit:
    """Small in-process budget for a public portfolio demo."""

    def __init__(self, maximum: int) -> None:
        self.maximum = maximum
        self.requests = deque()
        self.lock = threading.Lock()

    def allow(self) -> bool:
        now = time.monotonic()
        with self.lock:
            while self.requests and self.requests[0] <= now - 3600:
                self.requests.popleft()
            if len(self.requests) >= self.maximum:
                return False
            self.requests.append(now)
            return True


LIMIT = HourlyLimit(max(1, int(os.getenv("COPILOT_MAX_REQUESTS_PER_HOUR", "30"))))


async def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "articles": len(SERVICE.articles)})


def _analyze(ticket: str) -> dict:
    # One request at a time keeps the shared Gemini client and local Chroma index simple.
    with ANALYZE_LOCK:
        return SERVICE.analyze(ticket)


async def analyze(request: Request) -> JSONResponse:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        return JSONResponse({"error": "Content-Type must be application/json"}, status_code=415)
    try:
        length = int(request.headers.get("content-length", "0"))
        if length > MAX_REQUEST_BYTES:
            raise ValueError("Request body must be under 10 KB")
        body = await request.body()
        if not body or len(body) > MAX_REQUEST_BYTES:
            raise ValueError("Request body must be under 10 KB")
        payload = json.loads(body)
        if not isinstance(payload, dict) or not isinstance(payload.get("ticket"), str):
            raise ValueError("Expected a JSON object with ticket text")
        ticket = payload["ticket"].strip()
        if not 12 <= len(ticket) <= 5000:
            raise ValueError("Ticket must be between 12 and 5,000 characters")
    except (ValueError, json.JSONDecodeError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=422)

    if not LIMIT.allow():
        return JSONResponse(
            {"error": "Demo request limit reached. Please try again later."},
            status_code=429,
            headers={"Retry-After": "3600"},
        )
    try:
        result = await run_in_threadpool(_analyze, ticket)
    except RuntimeError as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)
    return JSONResponse(result, headers={"Cache-Control": "no-store"})


app = Starlette(routes=[
    Route("/api/health", health),
    Route("/api/analyze", analyze, methods=["POST"]),
    Mount("/", app=StaticFiles(directory=str(ROOT / "static"), html=True)),
])


def main() -> None:
    hosted = "PORT" in os.environ
    host = os.getenv("COPILOT_HOST", "0.0.0.0" if hosted else "127.0.0.1")
    port = int(os.getenv("PORT", os.getenv("COPILOT_PORT", "8765")))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
