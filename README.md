# Support Ticket Copilot

A hosted AI portfolio project for a fictional SaaS product, NexaDesk. Enter a support ticket to get a Gemini-suggested category, relevant knowledge-base articles, and an editable reply with article citations. A human agent reviews the reply before using it.

## What it demonstrates

- **Structured output:** Gemini chooses one of seven support categories.
- **RAG:** Gemini embeddings and Chroma retrieve relevant articles from a 12-article fictional knowledge base.
- **MCP:** The app calls a local knowledge-base MCP server over stdio using `search_articles` and `get_article` tools.
- **Grounding check:** A reply with missing or unknown article citations is rejected. This check does not prove every sentence is supported.
- **Evaluation:** A small, fictional challenge set measures category accuracy and article retrieval.

## Run locally

Python **3.11+** and a [Gemini API key](https://aistudio.google.com/app/apikey) are required. From the project folder:

```bash
python3.11 -m venv .venv-mcp
.venv-mcp/bin/python -m pip install -r requirements.txt
cp -n .env.example .env
# Add GEMINI_API_KEY=your-key to .env, replacing the placeholder if needed.
.venv-mcp/bin/python -m copilot.server
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). `.env` and `.cache` are ignored by Git. An environment variable named `GEMINI_API_KEY` also works. Use fictional tickets: the ticket and retrieved article text are sent to Google's hosted API. Google lists free-tier access for the default models, subject to [pricing and rate limits](https://ai.google.dev/gemini-api/docs/pricing).

The default models are `gemini-3.5-flash-lite` for classification and drafting, and `gemini-embedding-001` for retrieval. `GEMINI_CHAT_MODEL` and `GEMINI_EMBED_MODEL` override them. `COPILOT_HOST` and `COPILOT_PORT` change the local server address.

## Request flow

```text
Browser ticket
  → Gemini: classify the ticket
  → MCP search_articles: embed ticket and search Chroma
  → MCP get_article: fetch article steps
  → Gemini: draft a reply using those steps
  → Citation check → agent edits and copies the reply
```

The MCP server starts as a local subprocess for each analysis. It reads `data/articles.json` and uses `.cache/chroma` for article vectors. Missing article embeddings are generated in one API request, then reused until the article text or embedding model changes; each new ticket needs a query embedding. The MCP tools are read-only and can also be launched by another MCP client with `.venv-mcp/bin/python mcp_server.py`.

The app never sends a reply to a customer. It does not store submitted tickets or edited replies. Temporary Gemini HTTP 500/502/503/504 errors are retried up to three attempts; quota and key errors return immediately. The public API accepts JSON only and has an in-process limit of 30 analyses per hour, configurable with `COPILOT_MAX_REQUESTS_PER_HOUR`.

## Evaluate

Run focused tests without making API calls:

```bash
.venv-mcp/bin/python -m unittest discover -s tests -v
```

Run the fictional challenge set through the hosted flow. Start with three cases to limit API usage:

```bash
.venv-mcp/bin/python -m copilot.evaluate --limit 3
.venv-mcp/bin/python -m copilot.evaluate --json --limit 3
```

Remove `--limit` to run all 28 cases. The metrics and manual review guidance are in [docs/evaluation.md](docs/evaluation.md). The cases were written with the knowledge base, so they are a learning check, not evidence of real customer-ticket performance.

## Project files

| Path | Purpose |
| --- | --- |
| `data/articles.json` | Fictional knowledge-base articles |
| `data/evaluation_challenge.json` | Fictional evaluation tickets and expected labels |
| `copilot/gemini_client.py` | Hosted Gemini requests and retry handling |
| `copilot/semantic.py` | Chroma vector index |
| `copilot/mcp_server.py` | Read-only MCP tools |
| `copilot/mcp_client.py` | App-side MCP client |
| `copilot/service.py` | Classification, retrieval, drafting, and citation checks |
| `copilot/server.py` | ASGI API, static files, and request limit |
| `copilot/evaluate.py` | Evaluation command |
| `static/` | Browser interface |
| `render.yaml` | Render Free web service configuration |

## Deploy on Render

The repository includes a [Render Blueprint](https://render.com/docs/infrastructure-as-code) for a Free web service. After pushing this version to GitHub:

1. In Render, choose **New → Blueprint** and connect `singhkaran1203/support-ticket-copilot`.
2. Review the proposed Free service and enter `GEMINI_API_KEY` when Render prompts for the secret. Never put the key in GitHub or `render.yaml`.
3. Deploy, then check the service's `/api/health` path and try one fictional ticket at its `onrender.com` URL.

Render's Free services [spin down after 15 idle minutes and have an ephemeral filesystem](https://render.com/docs/free). The Chroma index will be rebuilt after a restart or spin-down. Cold starts and the first article search can take longer. The in-process request limit also resets on restart; it is a modest demo guard, not a substitute for authentication or provider-side quota limits. Keep real customer data out of this public learning demo.

NexaDesk and all included tickets and policies are fictional.
