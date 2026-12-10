"""Read-only MCP tools for NexaDesk's fictional knowledge base."""

from __future__ import annotations

import re
from typing import Dict, List

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .core import ROOT, load_articles
from .gemini_client import GeminiClient
from .semantic import SemanticSearch

mcp = MCPServer("NexaDesk Knowledge Base")
ARTICLES = {article.id: article for article in load_articles()}
_search = None


def _semantic() -> SemanticSearch:
    global _search
    if _search is None:
        _search = SemanticSearch(list(ARTICLES.values()), GeminiClient(), ROOT / ".cache" / "chroma")
    return _search


@mcp.tool()
def search_articles(query: str, limit: int = 3) -> Dict[str, List[dict]]:
    """Find relevant NexaDesk help articles for a support ticket; return article IDs and scores."""
    if not isinstance(query, str) or not 3 <= len(query.strip()) <= 5000:
        raise ToolError("Query must be 3 to 5,000 characters")
    if not 1 <= limit <= 3:
        raise ToolError("Limit must be between 1 and 3")
    hits = _semantic().search(query.strip(), limit)
    return {"hits": [{"id": hit["article"].id, "score": hit["score"]} for hit in hits]}


@mcp.tool()
def get_article(article_id: str) -> Dict[str, object]:
    """Get the title, summary, and exact support steps for a NexaDesk knowledge article."""
    if not isinstance(article_id, str) or not re.fullmatch(r"KB-\d{3}", article_id):
        raise ToolError("Article ID must look like KB-101")
    article = ARTICLES.get(article_id)
    if article is None:
        raise ToolError("Article not found")
    return article.public()


if __name__ == "__main__":
    mcp.run()
