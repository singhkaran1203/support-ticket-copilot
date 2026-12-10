"""Small wrapper around Google's hosted Gemini API."""

from __future__ import annotations

import os
import time
from typing import Dict, List, Optional

from .core import ROOT

try:
    from dotenv import load_dotenv
except ImportError:
    pass  # Missing dependencies are reported when a hosted request is made.
else:
    load_dotenv(ROOT / ".env", override=False)


class GeminiServiceError(RuntimeError):
    """A configuration or API error suitable for the web interface."""


class GeminiClient:
    TRANSIENT_STATUSES = {500, 502, 503, 504}

    def __init__(self) -> None:
        self.chat_model = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite")
        self.embed_model = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key or api_key == "replace-with-your-gemini-api-key":
            raise GeminiServiceError("Set GEMINI_API_KEY in your terminal or .env before using Hosted AI.")
        try:
            from google import genai
        except ImportError as exc:
            raise GeminiServiceError(
                "Google Gen AI SDK is missing. Install dependencies with: python -m pip install -r requirements.txt"
            ) from exc
        self._client = genai.Client(api_key=api_key)
        return self._client

    @staticmethod
    def _request_error(exc: Exception) -> GeminiServiceError:
        status = getattr(exc, "code", None)
        if status == 429:
            return GeminiServiceError("Gemini API free-tier quota was reached. Check Google AI Studio rate limits and try later.")
        if status in (400, 404):
            return GeminiServiceError(f"Gemini API returned HTTP {status}. Check the configured model names and project access.")
        if status in (401, 403):
            return GeminiServiceError(f"Gemini API returned HTTP {status}. Check your API key and project access.")
        if status in GeminiClient.TRANSIENT_STATUSES:
            return GeminiServiceError(f"Gemini API remained unavailable (HTTP {status}) after three attempts. Try again later.")
        if status:
            return GeminiServiceError(f"Gemini API returned HTTP {status}. Please try again later.")
        return GeminiServiceError("Could not connect to the Gemini API. Check your network connection.")

    def _request(self, call):
        for attempt in range(3):
            try:
                return call()
            except Exception as exc:
                if getattr(exc, "code", None) in self.TRANSIENT_STATUSES and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                raise self._request_error(exc) from exc

    def _embed(self, text: str, task_type: str) -> List[float]:
        client = self._get_client()
        from google.genai import types
        config = types.EmbedContentConfig(task_type=task_type)
        result = self._request(lambda: client.models.embed_content(
                model=self.embed_model,
                contents=text,
                config=config,
            ))
        if not result.embeddings or not result.embeddings[0].values:
            raise GeminiServiceError("Gemini did not return an embedding vector.")
        return list(result.embeddings[0].values)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed a set of knowledge articles in one API request."""
        if not texts:
            return []
        client = self._get_client()
        from google.genai import types
        config = types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT")
        result = self._request(lambda: client.models.embed_content(
            model=self.embed_model,
            contents=texts,
            config=config,
        ))
        embeddings = result.embeddings or []
        if len(embeddings) != len(texts) or any(not item.values for item in embeddings):
            raise GeminiServiceError("Gemini did not return an embedding for every article.")
        return [list(item.values) for item in embeddings]

    def embed_query(self, text: str) -> List[float]:
        return self._embed(text, "RETRIEVAL_QUERY")

    def chat(self, instructions: str, user: str, json_schema: Optional[Dict[str, object]] = None) -> str:
        client = self._get_client()
        from google.genai import types
        config_options: Dict[str, object] = {
            "system_instruction": instructions,
            "max_output_tokens": 1200,
        }
        if json_schema is not None:
            config_options.update(response_mime_type="application/json", response_schema=json_schema)
        config = types.GenerateContentConfig(**config_options)
        response = self._request(lambda: client.models.generate_content(
                model=self.chat_model,
                contents=user,
                config=config,
            ))
        content = (response.text or "").strip()
        if not content:
            raise GeminiServiceError("Gemini returned an empty response. Please try again.")
        return content
