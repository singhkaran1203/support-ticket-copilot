"""Local Chroma vector index backed by hosted Gemini embeddings."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, List, Sequence

from .core import Article
from .gemini_client import GeminiClient


class SemanticSearch:
    def __init__(self, articles: Sequence[Article], gemini: GeminiClient, index_dir: Path) -> None:
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError("Chroma is missing. Install dependencies with: python -m pip install -r requirements.txt") from exc
        self.articles = {article.id: article for article in articles}
        self.gemini = gemini
        index_dir.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(index_dir))
        signature = gemini.embed_model + "\n" + "\n".join(
            f"{article.id}:{article.text}" for article in articles
        )
        model_key = hashlib.sha256(signature.encode()).hexdigest()[:10]
        self.collection = client.get_or_create_collection(name=f"nexadesk-{model_key}")
        missing = [article for article in articles if article.id not in set(self.collection.get(ids=[a.id for a in articles])["ids"])]
        if missing:
            vectors = gemini.embed_documents([article.text for article in missing])
            self.collection.upsert(
                ids=[article.id for article in missing],
                embeddings=vectors,
                documents=[article.text for article in missing],
                metadatas=[{"category": article.category, "title": article.title} for article in missing],
            )

    def search(self, ticket: str, limit: int = 3) -> List[Dict[str, object]]:
        result = self.collection.query(query_embeddings=[self.gemini.embed_query(ticket)], n_results=limit)
        ids = result.get("ids", [[]])[0]
        distances = result.get("distances", [[]])[0]
        return [
            {"article": self.articles[article_id], "score": round(1.0 / (1.0 + float(distance)), 3)}
            for article_id, distance in zip(ids, distances) if article_id in self.articles
        ]
