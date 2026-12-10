import unittest

from copilot.evaluate import evaluate, load_cases


class EvaluationTests(unittest.TestCase):
    def test_challenge_labels_reference_real_articles(self):
        cases = load_cases()
        self.assertEqual(len(cases), 28)
        self.assertEqual(sum(case["article_id"] is None for case in cases), 4)

    def test_limit_evaluates_only_selected_cases(self):
        cases = load_cases()

        class FakeService:
            def analyze(self, ticket):
                case = next(case for case in cases if case["ticket"] == ticket)
                article = {"id": case["article_id"]} if case["article_id"] else None
                return {"category": case["category"], "articles": [article] if article else []}

        report = evaluate(limit=2, service=FakeService())
        self.assertEqual(report["cases"], 2)
        self.assertEqual(report["category_accuracy"], 1.0)
        self.assertEqual(report["article_hit_at_1"], 1.0)
