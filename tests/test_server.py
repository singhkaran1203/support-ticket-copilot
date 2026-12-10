"""Check the public HTTP boundary without calling Gemini."""

import asyncio
import os
import unittest
from unittest.mock import patch

import httpx

from copilot import server


class ServerTests(unittest.TestCase):
    def test_platform_port_binds_public_interface(self):
        with patch.dict(os.environ, {"PORT": "10000"}):
            with patch("copilot.server.uvicorn.run") as run:
                server.main()
        self.assertEqual(run.call_args.kwargs["host"], "0.0.0.0")
        self.assertEqual(run.call_args.kwargs["port"], 10000)

    def test_health_and_invalid_requests(self):
        async def check():
            transport = httpx.ASGITransport(app=server.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                health = await client.get("/api/health")
                self.assertEqual(health.status_code, 200)
                self.assertEqual(health.json()["articles"], 12)
                self.assertEqual((await client.post("/api/analyze", content="text")).status_code, 415)
                invalid = await client.post("/api/analyze", json={"ticket": "short"})
                self.assertEqual(invalid.status_code, 422)

        asyncio.run(check())

    def test_request_budget_limits_public_requests(self):
        async def check():
            transport = httpx.ASGITransport(app=server.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                ticket = {"ticket": "My payment failed this morning"}
                first = await client.post("/api/analyze", json=ticket)
                second = await client.post("/api/analyze", json=ticket)
                self.assertEqual(first.status_code, 200)
                self.assertEqual(second.status_code, 429)

        with patch.object(server, "LIMIT", server.HourlyLimit(1)):
            with patch.object(server, "_analyze", return_value={"category": "Billing"}):
                asyncio.run(check())
