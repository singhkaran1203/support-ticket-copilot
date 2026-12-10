"""Connect the copilot to its knowledge-base MCP server over stdio."""

from __future__ import annotations

import asyncio
import os
import sys
from typing import Dict, List

from .core import Article, ROOT


class MCPKnowledgeError(RuntimeError):
    """A knowledge-base MCP connection or tool error."""


def _server_env() -> dict[str, str]:
    """Forward only the hosted embedding settings needed by the MCP subprocess."""
    names = ("GEMINI_API_KEY", "GEMINI_EMBED_MODEL")
    return {name: os.environ[name] for name in names if name in os.environ}


def _payload(result, tool: str) -> dict:
    if result.is_error or not isinstance(result.structured_content, dict):
        raise MCPKnowledgeError(f"MCP {tool} failed")
    data = result.structured_content.get("result", result.structured_content)
    if not isinstance(data, dict):
        raise MCPKnowledgeError(f"MCP {tool} returned invalid data")
    return data


class MCPKnowledgeSearch:
    async def _search(self, ticket: str) -> List[Dict[str, object]]:
        try:
            from mcp import Client, StdioServerParameters
        except ImportError as exc:
            raise MCPKnowledgeError(
                "MCP SDK is missing. Use Python 3.11+ and install requirements.txt."
            ) from exc

        server = StdioServerParameters(
            command=sys.executable, args=[str(ROOT / "mcp_server.py")],
            env=_server_env(),
        )
        try:
            async with Client(server, read_timeout_seconds=60) as client:
                search = await client.call_tool("search_articles", {"query": ticket, "limit": 3})
                rows = _payload(search, "article search").get("hits")
                if not isinstance(rows, list):
                    raise MCPKnowledgeError("MCP article search returned invalid data")
                hits = []
                for row in rows:
                    if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                        raise MCPKnowledgeError("MCP article search returned invalid data")
                    result = await client.call_tool("get_article", {"article_id": row["id"]})
                    article = Article(**_payload(result, "article lookup"))
                    if article.id != row["id"]:
                        raise MCPKnowledgeError("MCP returned an unexpected article")
                    hits.append({"article": article, "score": float(row["score"])})
                return hits
        except MCPKnowledgeError:
            raise
        except Exception as exc:
            raise MCPKnowledgeError("Could not connect to the knowledge-base MCP server. Check the terminal for details.") from exc

    def search(self, ticket: str) -> List[Dict[str, object]]:
        return asyncio.run(self._search(ticket))
