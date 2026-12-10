"""Exercise the read-only knowledge-base tools through the MCP protocol."""

import asyncio
import importlib.util
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from copilot.core import load_articles
from copilot.mcp_client import _payload, _server_env


@unittest.skipIf(importlib.util.find_spec("mcp") is None, "Install requirements.txt")
class MCPTests(unittest.TestCase):
    def test_mcp_subprocess_receives_only_embedding_settings(self):
        with patch.dict("os.environ", {
            "GEMINI_API_KEY": "test-key",
            "GEMINI_EMBED_MODEL": "test-embedding-model",
            "UNRELATED_SECRET": "do-not-forward",
        }, clear=True):
            self.assertEqual(_server_env(), {
                "GEMINI_API_KEY": "test-key",
                "GEMINI_EMBED_MODEL": "test-embedding-model",
            })

    def test_tool_discovery_and_article_lookup(self):
        from mcp import Client
        from copilot.mcp_server import mcp

        async def check():
            async with Client(mcp, raise_exceptions=True) as client:
                names = {tool.name for tool in (await client.list_tools()).tools}
                self.assertEqual(names, {"search_articles", "get_article"})
                result = await client.call_tool("get_article", {"article_id": "KB-201"})
                self.assertFalse(result.is_error)
                self.assertEqual(_payload(result, "article lookup")["id"], "KB-201")
                self.assertTrue(_payload(result, "article lookup")["steps"])

        asyncio.run(check())

    def test_search_tool_returns_ids_without_duplicating_steps(self):
        from mcp import Client
        from copilot.mcp_server import mcp

        article = next(article for article in load_articles() if article.id == "KB-201")
        fake = SimpleNamespace(search=lambda query, limit: [{"article": article, "score": 0.9}])

        async def check():
            async with Client(mcp, raise_exceptions=True) as client:
                result = await client.call_tool("search_articles", {"query": "Payment failed", "limit": 3})
                self.assertFalse(result.is_error)
                self.assertEqual(_payload(result, "article search"), {"hits": [{"id": "KB-201", "score": 0.9}]})

        with patch("copilot.mcp_server._semantic", return_value=fake):
            asyncio.run(check())
