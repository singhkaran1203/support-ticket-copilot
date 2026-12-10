"""Evaluate the hosted copilot on fictional challenge tickets."""

from __future__ import annotations

import argparse
import json
from typing import Dict, List, Optional

from .core import CATEGORIES, ROOT, load_articles
from .service import CopilotService

CASES_PATH = ROOT / "data" / "evaluation_challenge.json"


def load_cases() -> List[Dict[str, object]]:
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("Evaluation dataset must be a nonempty list")
    articles = {article.id: article for article in load_articles()}
    for index, case in enumerate(cases, 1):
        if not isinstance(case, dict) or not isinstance(case.get("ticket"), str) or not case["ticket"].strip():
            raise ValueError(f"Case {index} needs ticket text")
        category = case.get("category")
        article_id = case.get("article_id")
        if category not in CATEGORIES:
            raise ValueError(f"Case {index} has an unknown category")
        if category == "Other":
            if article_id is not None:
                raise ValueError(f"Case {index} must not expect an article for Other")
        elif article_id not in articles or articles[article_id].category != category:
            raise ValueError(f"Case {index} expects an article outside its category")
    return cases


def _rate(rows: List[Dict[str, object]], field: str) -> Optional[float]:
    return round(sum(bool(row[field]) for row in rows) / len(rows), 3) if rows else None


def evaluate(limit: Optional[int] = None, service: Optional[CopilotService] = None) -> dict:
    cases = load_cases()
    if limit is not None:
        if limit < 1:
            raise ValueError("Limit must be at least 1")
        cases = cases[:limit]
    service = service or CopilotService()
    results = []
    for case in cases:
        answer = service.analyze(case["ticket"])
        ids = [article["id"] for article in answer["articles"]]
        expected = case["article_id"]
        results.append({
            "ticket": case["ticket"],
            "tag": case.get("tag", "challenge"),
            "expected_category": case["category"],
            "predicted_category": answer["category"],
            "expected_article": expected,
            "retrieved_articles": ids,
            "category_correct": answer["category"] == case["category"],
            "hit_at_1": bool(expected and ids and ids[0] == expected),
            "hit_at_3": bool(expected and expected in ids[:3]),
            "no_article_correct": expected is None and not ids,
        })
    answerable = [row for row in results if row["expected_article"] is not None]
    no_answer = [row for row in results if row["expected_article"] is None]
    return {
        "cases": len(results),
        "answerable_cases": len(answerable),
        "no_answer_cases": len(no_answer),
        "category_accuracy": _rate(results, "category_correct"),
        "article_hit_at_1": _rate(answerable, "hit_at_1"),
        "article_hit_at_3": _rate(answerable, "hit_at_3"),
        "no_article_accuracy": _rate(no_answer, "no_article_correct"),
        "details": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the hosted copilot on fictional tickets")
    parser.add_argument("--limit", type=int, help="Run only the first N cases to limit API usage")
    parser.add_argument("--json", action="store_true", help="Print complete JSON results")
    args = parser.parse_args()
    try:
        report = evaluate(limit=args.limit)
    except (ValueError, RuntimeError) as exc:
        parser.exit(2, f"Evaluation failed: {exc}\n")
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print(f"Challenge cases: {report['cases']}")
    print(f"Category accuracy: {report['category_accuracy']:.1%}")
    print(f"Article hit@1: {report['article_hit_at_1']:.1%} ({report['answerable_cases']} answerable cases)")
    print(f"Article hit@3: {report['article_hit_at_3']:.1%} ({report['answerable_cases']} answerable cases)")
    if report["no_article_accuracy"] is not None:
        print(f"No-article accuracy: {report['no_article_accuracy']:.1%} ({report['no_answer_cases']} cases)")
    for row in report["details"]:
        correct_article = row["hit_at_3"] if row["expected_article"] else row["no_article_correct"]
        if not (row["category_correct"] and correct_article):
            print(f"MISS: {row['ticket']} | expected {row['expected_category']} / {row['expected_article']} | got {row['predicted_category']} / {row['retrieved_articles']}")


if __name__ == "__main__":
    main()
