# Customer Support Assistant — Google ADK

A customer support agent built with the [Google Agent Development Kit (ADK)](https://google.github.io/adk-docs/).
"Ada" answers questions from a knowledge base (RAG), can open a support ticket,
and can escalate to a human. It uses **Gemini 2.5 Flash** and the **built-in ADK
web UI** for the frontend, and is designed to deploy to **Cloud Run**.

## Architecture

```
User ──> ADK Dev Web UI ──> Agent REST API (FastAPI, served by ADK)
                                   │
                            root_agent (Gemini 2.5 Flash)
                                   │  tools:
                                   ├─ search_knowledge_base()  -> local files | Vertex AI RAG Engine
                                   ├─ create_support_ticket()  -> in-memory | Firestore
                                   └─ escalate_to_human()      -> human handoff
```

The tools are **mode-aware** (see `customer_support/config.py`), so the same
code runs in two modes without changing `agent.py` — you flip modes purely with
environment variables:

- **Phase 1 (default):** runs fully locally — retrieval scores the markdown files
  in `customer_support/knowledge_base/`, tickets are mocked in memory. Only needs
  an AI Studio API key.
- **Phase 2:** set `RAG_CORPUS` to use **Vertex AI RAG Engine** for retrieval and
  `TICKETS_BACKEND=firestore` to persist tickets to **Firestore**.

## Project layout

```
customer_support/
├── __init__.py            # exposes the agent package to ADK
├── agent.py               # defines root_agent (entry point, unchanged across phases)
├── tools.py               # mode-aware tools (local ↔ Vertex RAG / Firestore)
├── config.py              # env-driven config flags
├── prompts.py             # system instruction
└── knowledge_base/        # sample support docs used for local RAG
scripts/
└── setup_rag_corpus.py    # Phase 2: create the RAG corpus and ingest docs
requirements.txt
Dockerfile                 # optional, for custom Cloud Run builds
.env.example
```

## 1. Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create the agent's env file (ADK reads the `.env` next to the agent package):

```bash
cp .env.example customer_support/.env
```

For the fastest start, get a key from [Google AI Studio](https://aistudio.google.com/apikey)
and set in `customer_support/.env`:

```
GOOGLE_GENAI_USE_VERTEXAI=FALSE
GOOGLE_API_KEY=your-ai-studio-api-key
```

## 2. Run locally

Terminal chat:

```bash
adk run customer_support
```

Web UI (recommended — shows the tool-call trace) at http://localhost:8000:

```bash
adk web .
```

Try these:
- *"What's your return policy?"* → calls `search_knowledge_base`, answers from the doc.
- *"How much is express shipping?"* → answers from `shipping.md`.
- *"My order arrived smashed and I'm furious."* → escalates / offers a ticket.
- *"Please open a high priority ticket for a double charge."* → creates a ticket and returns the id.

## 3. Switch to Vertex AI (your GCP project)

```bash
gcloud auth login
gcloud config set project <PROJECT_ID>
gcloud services enable aiplatform.googleapis.com run.googleapis.com
```

Then in `customer_support/.env`:

```
GOOGLE_GENAI_USE_VERTEXAI=TRUE
GOOGLE_CLOUD_PROJECT=<PROJECT_ID>
GOOGLE_CLOUD_LOCATION=us-central1
```

Re-run `adk web .` to confirm it still works against Vertex AI.

## 4. Deploy to Cloud Run

```bash
adk deploy cloud_run \
  --project=$GOOGLE_CLOUD_PROJECT \
  --region=$GOOGLE_CLOUD_LOCATION \
  --service_name=customer-support \
  --with_ui \
  ./customer_support
```

`--with_ui` bundles the same dev UI with the deployed REST API. Open the Cloud
Run URL it prints and repeat the test prompts above.

> The included `Dockerfile` is only needed if you prefer a custom build with
> `gcloud run deploy`; the `adk deploy` command above builds the image for you.

## 5. Phase 2 — Vertex AI RAG Engine + Firestore

This upgrades retrieval to a managed Vertex AI RAG Engine corpus and persists
tickets to Firestore. No changes to `agent.py` — only env vars.

### 5a. Enable APIs & auth

```bash
gcloud services enable aiplatform.googleapis.com firestore.googleapis.com
gcloud auth application-default login
# One-time: create a Firestore database (Native mode) if you don't have one
gcloud firestore databases create --location=$GOOGLE_CLOUD_LOCATION
```

### 5b. Build the RAG corpus and ingest the docs

```bash
python scripts/setup_rag_corpus.py
```

This creates a corpus named `customer-support-kb` (reused if it already exists),
uploads every doc in `knowledge_base/`, and prints the corpus resource name.

### 5c. Switch the agent over

Add to `customer_support/.env` (corpus name from the script output):

```
RAG_CORPUS=projects/<num>/locations/us-central1/ragCorpora/<id>
TICKETS_BACKEND=firestore
```

Re-run `adk web .` and ask a policy question — retrieval now comes from the
managed corpus, and opening a ticket writes a document to the
`support_tickets` Firestore collection. If a Vertex/Firestore call fails, the
tools fall back (local retrieval / in-memory ticket) so the agent stays usable.

When deploying to Cloud Run, pass the same vars (the deploy command sets them
from the agent's `.env`, or use `--set_env_vars`).

## Next steps

- Add a custom Next.js frontend against the agent's REST API if a branded UI is wanted.
- Add evals with `adk eval` and ticket-status lookups backed by Firestore.
