"""Central configuration for the customer support agent.

Reads settings from the agent's `.env` (loaded here so both the ADK runtime and
the standalone scripts see the same values). These flags let the same code run
in two modes without touching `agent.py`:

  Phase 1 (default): local markdown retrieval + in-memory tickets. No GCP needed.
  Phase 2: set RAG_CORPUS and TICKETS_BACKEND=firestore to use Vertex AI RAG
           Engine and Firestore.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Load the .env that sits next to the agent package (idempotent).
load_dotenv(Path(__file__).parent / ".env")

# --- GCP project ---
GOOGLE_CLOUD_PROJECT = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
GOOGLE_CLOUD_LOCATION = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1").strip()

# --- Retrieval (search_knowledge_base) ---
# Full corpus resource name, e.g.
# projects/<num>/locations/us-central1/ragCorpora/<id>
# When set, retrieval uses Vertex AI RAG Engine; otherwise local files.
RAG_CORPUS = os.environ.get("RAG_CORPUS", "").strip()
USE_VERTEX_RAG = bool(RAG_CORPUS)
RAG_TOP_K = int(os.environ.get("RAG_TOP_K", "3"))

# --- Tickets (create_support_ticket) ---
# "memory" (default) returns a mock ticket; "firestore" persists to Firestore.
TICKETS_BACKEND = os.environ.get("TICKETS_BACKEND", "memory").strip().lower()
USE_FIRESTORE_TICKETS = TICKETS_BACKEND == "firestore"
FIRESTORE_COLLECTION = os.environ.get("FIRESTORE_COLLECTION", "support_tickets").strip()

# --- Shared ---
# Display name used when creating / looking up the RAG corpus.
RAG_CORPUS_DISPLAY_NAME = os.environ.get(
    "RAG_CORPUS_DISPLAY_NAME", "customer-support-kb"
).strip()
EMBEDDING_MODEL = os.environ.get(
    "EMBEDDING_MODEL", "publishers/google/models/text-embedding-005"
).strip()
