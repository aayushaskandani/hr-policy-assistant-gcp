"""CLI script for running incremental or full HR policy document ingestion.

Usage:
    uv run python scripts/ingest.py
    uv run python scripts/ingest.py --force
"""

from __future__ import annotations

import argparse
import json

from hr_rag.config import get_settings
from hr_rag.ingestion.embeddings import EmbeddingService
from hr_rag.ingestion.pipeline import IngestionPipeline
from hr_rag.logging_config import configure_logging
from hr_rag.retrieval.qdrant_store import QdrantHybridStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest HR policy documents into Qdrant.")
    parser.add_argument("--force", action="store_true", help="Recreate collection and re-index all files.")
    args = parser.parse_args()

    settings = get_settings()
    configure_logging(settings.log_level)
    embedder = EmbeddingService(settings)
    store = QdrantHybridStore(settings)
    pipeline = IngestionPipeline(settings.policies_dir, embedder, store)
    report = pipeline.run(force_reindex=args.force)
    print(json.dumps(report.model_dump(), indent=2))
    if report.errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
