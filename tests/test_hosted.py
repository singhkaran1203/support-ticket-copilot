"""Check the Gemini workflow without making hosted API calls."""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from copilot.core import load_articles
from copilot.gemini_client import GeminiClient, GeminiServiceError
from copilot.service import CopilotService


class FakeModels:
    def __init__(self):
        self.chat_calls = []
        self.embed_calls = []

    def generate_content(self, **options):
        self.chat_calls.append(options)
        return SimpleNamespace(text='{"category":"Billing","reason":"Payment issue"}')

    def embed_content(self, **options):
        self.embed_calls.append(options)
        contents = options["contents"]
        texts = contents if isinstance(contents, list) else [contents]
        vectors = [
            SimpleNamespace(values=[1.0, 0.0] if "password" in item.lower() else [0.0, 1.0])
            for item in texts
        ]
        return SimpleNamespace(embeddings=vectors)


class HostedTests(unittest.TestCase):
    def test_missing_key_has_actionable_error(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            with self.assertRaisesRegex(GeminiServiceError, "GEMINI_API_KEY"):
                CopilotService().analyze("My payment failed this morning")

    def test_quota_error_is_actionable(self):
        error = Exception("quota")
        error.code = 429
        self.assertIn("quota", str(GeminiClient._request_error(error)))

    def test_temporary_server_error_retries_then_succeeds(self):
        client = GeminiClient()
        calls = []
        error = Exception("unavailable")
        error.code = 503

        def request():
            calls.append(1)
            if len(calls) < 3:
                raise error
            return "ready"

        with patch("copilot.gemini_client.time.sleep") as pause:
            self.assertEqual(client._request(request), "ready")
        self.assertEqual(len(calls), 3)
        self.assertEqual([item.args[0] for item in pause.call_args_list], [1, 2])

    def test_quota_error_does_not_retry(self):
        client = GeminiClient()
        error = Exception("quota")
        error.code = 429
        calls = []

        def request():
            calls.append(1)
            raise error

        with patch("copilot.gemini_client.time.sleep") as pause:
            with self.assertRaisesRegex(GeminiServiceError, "quota"):
                client._request(request)
        self.assertEqual(len(calls), 1)
        pause.assert_not_called()

    def test_gemini_request_shapes(self):
        if importlib.util.find_spec("google") is None or importlib.util.find_spec("google.genai") is None:
            self.skipTest("Install requirements.txt to test Gemini request shapes")
        models = FakeModels()
        client = GeminiClient()
        with patch.object(client, "_get_client", return_value=SimpleNamespace(models=models)):
            result = client.chat("Classify", "My payment failed", json_schema={"type": "OBJECT"})
            client.chat("Draft", "Customer ticket")
            documents = client.embed_documents(["password reset", "billing card"])
            query = client.embed_query("password reset")
        self.assertIn("Billing", result)
        self.assertEqual(models.chat_calls[0]["config"].response_mime_type, "application/json")
        self.assertEqual(models.chat_calls[0]["config"].system_instruction, "Classify")
        self.assertIsNone(models.chat_calls[1]["config"].response_mime_type)
        self.assertEqual(models.embed_calls[0]["model"], client.embed_model)
        self.assertEqual(models.embed_calls[0]["config"].task_type, "RETRIEVAL_DOCUMENT")
        self.assertEqual(models.embed_calls[1]["config"].task_type, "RETRIEVAL_QUERY")
        self.assertEqual(len(models.embed_calls[0]["contents"]), 2)
        self.assertEqual(documents[0], query)

    def test_hosted_workflow_uses_mcp_articles(self):
        service = CopilotService()
        article = next(article for article in service.articles if article.id == "KB-201")
        hit = {"article": article, "score": 0.9}
        service.knowledge = SimpleNamespace(search=lambda ticket: [hit])
        service.gemini = SimpleNamespace(
            chat_model="test-chat", embed_model="test-embed",
            chat=lambda instructions, user, json_schema=None: (
                '{"category":"Billing","reason":"Payment issue"}' if json_schema
                else "Ask the owner to update the card [KB-201]."
            ),
        )
        answer = service.analyze("My company payment failed this morning")
        self.assertEqual(answer["category"], "Billing")
        self.assertEqual(answer["articles"][0]["id"], "KB-201")
        self.assertIn("[KB-201]", answer["draft"])
        self.assertIn("MCP", answer["methods"]["retrieval"])

    def test_invalid_citation_is_rejected(self):
        service = CopilotService()
        article = next(article for article in service.articles if article.id == "KB-201")
        service.knowledge = SimpleNamespace(search=lambda ticket: [{"article": article, "score": 0.9}])
        service.gemini = SimpleNamespace(
            chat_model="test-chat", embed_model="test-embed",
            chat=lambda instructions, user, json_schema=None: (
                '{"category":"Billing","reason":"Payment issue"}' if json_schema
                else "Please try these steps [KB-999]."
            ),
        )
        with self.assertRaisesRegex(GeminiServiceError, "citation check"):
            service.analyze("My company payment failed this morning")

    def test_no_matching_category_uses_gemini_draft(self):
        service = CopilotService()
        service.knowledge = SimpleNamespace(search=lambda ticket: self.fail("MCP search should not run"))
        service.gemini = SimpleNamespace(
            chat_model="test-chat", embed_model="test-embed",
            chat=lambda instructions, user, json_schema=None: (
                '{"category":"Other","reason":"No support topic applies"}' if json_schema
                else "Could you share more details? A human agent will review your request."
            ),
        )
        answer = service.analyze("What is the weather near your office?")
        self.assertEqual(answer["articles"], [])
        self.assertIn("human agent", answer["draft"])

    def test_chroma_reuses_article_vectors(self):
        if (importlib.util.find_spec("chromadb") is None or importlib.util.find_spec("google") is None
                or importlib.util.find_spec("google.genai") is None):
            self.skipTest("Install requirements.txt to test Chroma")
        from copilot.semantic import SemanticSearch

        articles = [article for article in load_articles() if article.id in ("KB-101", "KB-201")]
        models = FakeModels()
        client = GeminiClient()
        with patch.object(client, "_get_client", return_value=SimpleNamespace(models=models)):
            with tempfile.TemporaryDirectory() as directory:
                search = SemanticSearch(articles, client, Path(directory))
                self.assertEqual(len(models.embed_calls), 1)
                self.assertEqual(search.search("password reset", limit=1)[0]["article"].id, "KB-101")
                SemanticSearch(articles, client, Path(directory))
                self.assertEqual(len(models.embed_calls), 2)  # Only the query was added.


if __name__ == "__main__":
    unittest.main()
