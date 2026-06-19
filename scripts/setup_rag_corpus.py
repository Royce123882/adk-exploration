#!/usr/bin/env python3
"""Create (or reuse) a Vertex AI RAG Engine corpus and ingest the knowledge base.

Phase 2 setup. Run once against your GCP project to build the managed corpus,
then copy the printed corpus resource name into RAG_CORPUS in
`customer_support/.env`.

Prerequisites:
  gcloud auth application-default login
  gcloud config set project <PROJECT_ID>
  gcloud services enable aiplatform.googleapis.com
  pip install -r requirements.txt   # with the Phase 2 deps uncommented

Usage:
  python scripts/setup_rag_corpus.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make the customer_support package importable when run from repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from customer_support import config  # noqa: E402

KB_DIR = Path(__file__).resolve().parent.parent / "customer_support" / "knowledge_base"


def main() -> int:
    if not config.GOOGLE_CLOUD_PROJECT:
        print("ERROR: set GOOGLE_CLOUD_PROJECT in customer_support/.env first.")
        return 1

    import vertexai
    from vertexai import rag
    from vertexai.rag.utils.resources import VertexPredictionEndpoint

    vertexai.init(
        project=config.GOOGLE_CLOUD_PROJECT,
        location=config.GOOGLE_CLOUD_LOCATION,
    )

    display_name = config.RAG_CORPUS_DISPLAY_NAME

    # Reuse an existing corpus with the same display name if present.
    corpus = next(
        (c for c in rag.list_corpora() if c.display_name == display_name), None
    )
    if corpus is None:
        print(f"Creating corpus '{display_name}' (embedding: {config.EMBEDDING_MODEL})")
        backend_config = rag.RagVectorDbConfig(
            rag_embedding_model_config=rag.RagEmbeddingModelConfig(
                vertex_prediction_endpoint=VertexPredictionEndpoint(
                    publisher_model=config.EMBEDDING_MODEL
                )
            )
        )
        corpus = rag.create_corpus(
            display_name=display_name,
            description="Customer support knowledge base",
            backend_config=backend_config,
        )
    else:
        print(f"Reusing existing corpus '{display_name}'")

    print(f"Corpus resource name: {corpus.name}")

    # Upload each markdown doc in the knowledge base.
    docs = sorted(KB_DIR.glob("*.md"))
    if not docs:
        print(f"WARNING: no .md files found in {KB_DIR}")
    for doc in docs:
        print(f"  uploading {doc.name} ...")
        rag.upload_file(
            corpus_name=corpus.name,
            path=str(doc),
            display_name=doc.name,
            description=f"Support doc: {doc.stem}",
        )

    print("\nDone. Add this to customer_support/.env:")
    print(f"  RAG_CORPUS={corpus.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
