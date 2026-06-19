"""Tools for the customer support agent.

Each function is a plain Python function with type hints and a docstring. ADK
wraps these as FunctionTools automatically; the docstring is what the model reads
to decide when to call the tool.

The functions are mode-aware (see config.py) so `agent.py` never changes:
  - search_knowledge_base: local markdown scoring, or Vertex AI RAG Engine when
    RAG_CORPUS is set.
  - create_support_ticket: in-memory mock, or Firestore when
    TICKETS_BACKEND=firestore.
"""

from __future__ import annotations

import logging
import re
import uuid
from pathlib import Path

from . import config

logger = logging.getLogger(__name__)

_KB_DIR = Path(__file__).parent / "knowledge_base"

# Words too common to be useful as retrieval signal.
_STOPWORDS = {
    "the", "a", "an", "and", "or", "is", "are", "do", "does", "i", "you",
    "my", "to", "of", "for", "how", "what", "can", "with", "on", "in", "it",
    "this", "that", "your", "me", "we", "if",
}


def _tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in _STOPWORDS]


def _search_local(query: str) -> str:
    """Phase 1 retrieval: score the markdown files in ./knowledge_base/."""
    query_terms = set(_tokenize(query))
    if not query_terms or not _KB_DIR.exists():
        return "No relevant information found in the knowledge base."

    scored: list[tuple[int, str, str]] = []
    for doc in sorted(_KB_DIR.glob("*.md")):
        content = doc.read_text(encoding="utf-8")
        doc_terms = _tokenize(content)
        overlap = sum(1 for t in doc_terms if t in query_terms)
        if overlap > 0:
            topic = doc.stem.replace("_", " ").title()
            scored.append((overlap, topic, content.strip()))

    if not scored:
        return "No relevant information found in the knowledge base."

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[: config.RAG_TOP_K]
    return "\n\n---\n\n".join(f"# Source: {topic}\n{body}" for _, topic, body in top)


def _search_vertex_rag(query: str) -> str:
    """Phase 2 retrieval: query the Vertex AI RAG Engine corpus."""
    import vertexai
    from vertexai import rag

    vertexai.init(
        project=config.GOOGLE_CLOUD_PROJECT or None,
        location=config.GOOGLE_CLOUD_LOCATION or None,
    )
    response = rag.retrieval_query(
        text=query,
        rag_resources=[rag.RagResource(rag_corpus=config.RAG_CORPUS)],
        rag_retrieval_config=rag.RagRetrievalConfig(top_k=config.RAG_TOP_K),
    )

    contexts = getattr(getattr(response, "contexts", None), "contexts", []) or []
    if not contexts:
        return "No relevant information found in the knowledge base."

    chunks = []
    for ctx in contexts:
        source = (
            getattr(ctx, "source_display_name", "")
            or getattr(ctx, "source_uri", "")
            or "knowledge base"
        )
        topic = Path(source).stem.replace("_", " ").title() or source
        chunks.append(f"# Source: {topic}\n{getattr(ctx, 'text', '').strip()}")
    return "\n\n---\n\n".join(chunks)


def search_knowledge_base(query: str) -> str:
    """Search the support knowledge base for information relevant to a query.

    Use this for any question about store policies, shipping, returns, refunds,
    or account management. Returns the most relevant excerpts from the support
    documents, each labelled with its source topic.

    Args:
        query: The customer's question or the topic to look up.

    Returns:
        Relevant text excerpts from the knowledge base, or a message saying
        nothing relevant was found.
    """
    if config.USE_VERTEX_RAG:
        try:
            return _search_vertex_rag(query)
        except Exception:  # fall back so the agent can still respond/escalate
            logger.exception("Vertex AI RAG retrieval failed; falling back to local")
            return _search_local(query)
    return _search_local(query)


def create_support_ticket(summary: str, priority: str = "normal") -> dict:
    """Create a support ticket for issues that need human follow-up.

    Only call this when the customer asks to open a ticket, or when an issue
    cannot be resolved from the knowledge base and they want follow-up.

    Args:
        summary: A short description of the customer's issue.
        priority: One of "low", "normal", or "high". Use "high" for payment,
            security, or broken-order issues.

    Returns:
        A dict with the created ticket id, the summary, the priority, and where
        it was stored.
    """
    priority = priority.lower()
    if priority not in {"low", "normal", "high"}:
        priority = "normal"
    ticket_id = f"TKT-{uuid.uuid4().hex[:8].upper()}"
    ticket = {
        "ticket_id": ticket_id,
        "summary": summary,
        "priority": priority,
        "status": "open",
    }

    if config.USE_FIRESTORE_TICKETS:
        try:
            from google.cloud import firestore

            client = firestore.Client(project=config.GOOGLE_CLOUD_PROJECT or None)
            doc = dict(ticket, created_at=firestore.SERVER_TIMESTAMP)
            client.collection(config.FIRESTORE_COLLECTION).document(ticket_id).set(doc)
            ticket["stored"] = f"firestore:{config.FIRESTORE_COLLECTION}"
            return ticket
        except Exception:  # don't lose the ticket id if persistence fails
            logger.exception("Firestore write failed; returning unpersisted ticket")
            ticket["stored"] = "memory (firestore write failed)"
            return ticket

    ticket["stored"] = "memory"
    return ticket


def escalate_to_human(reason: str) -> str:
    """Hand the conversation off to a human support agent.

    Use this when the knowledge base cannot answer the question, or for
    sensitive matters such as billing disputes, damaged orders, or complaints.

    Args:
        reason: A brief explanation of why escalation is needed.

    Returns:
        A confirmation message to relay to the customer.
    """
    return (
        "I've escalated this to a human support specialist. "
        f"Reason: {reason}. "
        "Someone from our team will reach out shortly. Is there anything else "
        "I can help with in the meantime?"
    )
