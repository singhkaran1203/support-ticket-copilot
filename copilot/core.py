"""Fictional support knowledge-base data and categories."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
ARTICLES_PATH = ROOT / "data" / "articles.json"
CATEGORIES = (
    "Account access", "Billing", "Integrations", "Notifications",
    "Performance", "Data export", "Other",
)


@dataclass(frozen=True)
class Article:
    id: str
    category: str
    title: str
    summary: str
    steps: List[str]

    @property
    def text(self) -> str:
        return f"{self.title}. {self.summary} " + " ".join(self.steps)

    def public(self) -> Dict[str, object]:
        return {
            "id": self.id, "category": self.category, "title": self.title,
            "summary": self.summary, "steps": self.steps,
        }


def load_articles(path: Path = ARTICLES_PATH) -> List[Article]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    articles = [Article(**row) for row in rows]
    if len({article.id for article in articles}) != len(articles):
        raise ValueError("Knowledge base contains duplicate article IDs")
    return articles
