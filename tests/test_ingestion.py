"""Tests for multi-format parsing, chunking, and incremental ingestion."""

from __future__ import annotations

from pathlib import Path

from qdrant_client import QdrantClient

from hr_rag.config import Settings
from hr_rag.ingestion.chunker import chunk_document
from hr_rag.ingestion.embeddings import EmbeddingService
from hr_rag.ingestion.parsers import parse_policy_file
from hr_rag.ingestion.pipeline import IngestionPipeline
from hr_rag.retrieval.qdrant_store import QdrantHybridStore


def test_parse_all_formats(policies_dir: Path) -> None:
    files = list(policies_dir.iterdir())
    exts = {f.suffix.lower() for f in files if f.is_file()}
    assert {".pdf", ".docx", ".pptx"}.issubset(exts)

    for path in files:
        if path.suffix.lower() not in {".pdf", ".docx", ".pptx"}:
            continue
        parsed = parse_policy_file(path)
        assert parsed.title
        assert parsed.sections
        chunks = chunk_document(parsed)
        assert len(chunks) >= 2
        assert all(c.doc_id == parsed.doc_id for c in chunks)
        assert all(c.content_hash for c in chunks)


def test_incremental_ingestion_skips_unchanged_and_deletes_stale(tmp_path: Path) -> None:
    docs_dir = tmp_path / "policies"
    docs_dir.mkdir()
    p1 = docs_dir / "pto_policy.md"
    p1.write_text("# PTO Policy\nEmployees get 20 PTO days per year.", encoding="utf-8")

    settings = Settings(
        policies_dir=docs_dir,
        embedding_provider="local",
        embedding_dim=128,
        qdrant_collection="inc_test",
        session_db_path=tmp_path / "s.db",
    )
    store = QdrantHybridStore(settings, client=QdrantClient(":memory:"))
    embedder = EmbeddingService(settings)
    pipeline = IngestionPipeline(docs_dir, embedder, store)

    r1 = pipeline.run()
    assert r1.indexed_files == 1
    assert r1.skipped_unchanged == 0

    r2 = pipeline.run()
    assert r2.indexed_files == 0
    assert r2.skipped_unchanged == 1

    # Remove file and confirm stale vectors are pruned
    p1.unlink()
    r3 = pipeline.run()
    assert r3.deleted_stale_docs == 1
    assert store.count_chunks() == 0
