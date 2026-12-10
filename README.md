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

The MCP server starts as a local subprocess for each analysis. It reads `data/articles.json` and uses `.cache/chroma` for article vectors. Article embeddings are reused until the article text or embedding model changes; each new ticket needs a query embedding. The MCP tools are read-only and can also be launched by another MCP client with `.venv-mcp/bin/python mcp_server.py`.

The app never sends a reply to a customer. It does not store submitted tickets or edited replies. Temporary Gemini HTTP 500/502/503/504 errors are retried up to three attempts; quota and key errors return immediately.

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
| `copilot/server.py` | Local HTTP API and static-file server |
| `copilot/evaluate.py` | Evaluation command |
| `static/` | Browser interface |

## Before public deployment

The bundled HTTP server is for local development. A public deployment needs a production server, secret management for `GEMINI_API_KEY`, request limits, and a decision about persisting the Chroma cache. Keep real customer data out of this learning project until data handling and access controls are designed.

NexaDesk and all included tickets and policies are fictional.
