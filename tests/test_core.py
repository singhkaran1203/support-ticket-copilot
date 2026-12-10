import unittest

from copilot.core import load_articles
from copilot.service import CopilotService


class CoreTests(unittest.TestCase):
    def test_knowledge_base_has_unique_ids(self):
        articles = load_articles()
        self.assertEqual(len(articles), 12)
        self.assertEqual(len({article.id for article in articles}), 12)

    def test_short_ticket_is_rejected_before_api_calls(self):
        with self.assertRaisesRegex(ValueError, "between 12 and 5,000"):
            CopilotService().analyze("short")
