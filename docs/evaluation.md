# Evaluation guide

The 28 fictional cases in `data/evaluation_challenge.json` include paraphrases, distracting words, and four requests with no matching article. Run them with `.venv-mcp/bin/python -m copilot.evaluate`, or add `--limit 3` for a small API check.

The command reports:

- **Category accuracy:** correct categories divided by all cases.
- **Article hit@1 / hit@3:** expected article ranked first or within the first three, divided by cases with an expected article.
- **No-article accuracy:** no article returned, divided by the four cases labelled `Other`.

The knowledge base has only two articles per topic, so hit@3 is a weak metric. A citation check only confirms that the draft cites a retrieved article; it does not verify every claim. Review each generated draft manually for article relevance, factual support, and useful wording.

These cases were created alongside the knowledge base. For resume claims, collect a separate held-out set, record the model names and run date, and report both scores and failure examples. Do not describe these synthetic results as performance on real support tickets.
