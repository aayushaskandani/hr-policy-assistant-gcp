"""Tests for Qdrant hybrid RRF retrieval and reranking."""

from __future__ import annotations

from hr_rag.main import AppContainer


def test_hybrid_search_and_rerank_parental_leave(container: AppContainer) -> None:
    q = "How many weeks of paid parental leave do primary caregivers get?"
    dense = container.embedder.embed_dense(q)
    sparse = container.embedder.embed_sparse(q)
    candidates = container.store.hybrid_search(dense, sparse, top_k=10)
    assert candidates

    reranked, mode = container.reranker.rerank(q, candidates, top_k=3)
    assert mode == "local:stemmed-rrf"
    assert reranked
    top = reranked[0].chunk
    assert "leave_and_pto" in top.source_file
    assert "16 weeks" in top.text


def test_category_filter_restricts_results(container: AppContainer) -> None:
    q = "What is the annual stipend or allowance?"
    dense = container.embedder.embed_dense(q)
    sparse = container.embedder.embed_sparse(q)
    filtered = container.store.hybrid_search(
        dense, sparse, top_k=10, category="Benefits & Compensation"
    )
    assert filtered
    assert all(r.chunk.category == "Benefits & Compensation" for r in filtered)
