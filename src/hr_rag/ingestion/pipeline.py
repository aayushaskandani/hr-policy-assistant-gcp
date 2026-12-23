"""Incremental, idempotent ingestion pipeline for HR policy documents."""

from __future__ import annotations

import hashlib
import logging
import time
from pathlib import Path

from hr_rag.ingestion.chunker import chunk_document
from hr_rag.ingestion.embeddings import EmbeddingService
from hr_rag.ingestion.parsers import SUPPORTED_EXTENSIONS, parse_policy_file
from hr_rag.retrieval.qdrant_store import QdrantHybridStore
from hr_rag.schemas import IngestionReport

logger = logging.getLogger(__name__)


class IngestionPipeline:
    """Scans a policy folder, parses docs, embeds dense+sparse vectors, and syncs Qdrant."""

    def __init__(
        self,
        policies_dir: Path,
        embedder: EmbeddingService,
        store: QdrantHybridStore,
    ) -> None:
        self.policies_dir = Path(policies_dir)
        self.embedder = embedder
        self.store = store

    def run(self, force_reindex: bool = False) -> IngestionReport:
        start = time.perf_counter()
        report = IngestionReport()
        self.policies_dir.mkdir(parents=True, exist_ok=True)

        files = sorted(
            p
            for p in self.policies_dir.iterdir()
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
        )
        report.scanned_files = len(files)

        existing_hashes = {} if force_reindex else self.store.get_doc_hashes()
        seen_doc_ids: set[str] = set()
        corpus_fingerprint_parts: list[str] = []

        if force_reindex:
            self.store.recreate_collection(self.embedder.dim)

        for path in files:
            try:
                parsed = parse_policy_file(path)
                seen_doc_ids.add(parsed.doc_id)
                corpus_fingerprint_parts.append(f"{parsed.doc_id}:{parsed.doc_hash}")

                if not force_reindex and existing_hashes.get(parsed.doc_id) == parsed.doc_hash:
                    report.skipped_unchanged += 1
                    continue

                # Replace prior chunks for updated document
                if parsed.doc_id in existing_hashes:
                    self.store.delete_document(parsed.doc_id)

                chunks = chunk_document(parsed)
                if not chunks:
                    continue

                texts = [f"{c.title} | {c.section_heading}\n{c.text}" for c in chunks]
                dense_vectors = self.embedder.embed_dense_batch(texts)
                sparse_vectors = [self.embedder.embed_sparse(t) for t in texts]

                self.store.upsert_chunks(chunks, dense_vectors, sparse_vectors)
                report.indexed_files += 1
                report.total_chunks_upserted += len(chunks)
                logger.info("Indexed %s (%d chunks)", path.name, len(chunks))
            except Exception as exc:
                msg = f"{path.name}: {exc}"
                logger.exception("Failed ingesting %s", path.name)
                report.errors.append(msg)

        # Delete stale documents removed from disk
        if not force_reindex:
            stale_ids = set(existing_hashes.keys()) - seen_doc_ids
            for doc_id in stale_ids:
                self.store.delete_document(doc_id)
                report.deleted_stale_docs += 1

        report.corpus_version = hashlib.sha256(
            "|".join(sorted(corpus_fingerprint_parts)).encode("utf-8")
        ).hexdigest()[:12]
        report.duration_ms = int((time.perf_counter() - start) * 1000)
        return report
