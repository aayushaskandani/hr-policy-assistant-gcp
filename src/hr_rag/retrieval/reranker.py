from __future__ import annotations

import itertools
import logging

import httpx
from langsmith import traceable

from hr_rag.config import Settings
from hr_rag.ingestion.embeddings import tokenize
from hr_rag.schemas import RetrievedChunk

logger = logging.getLogger(__name__)
JINA_URL = "https://api.jina.ai/v1/rerank"
_GENERIC_TERMS = frozenset({"acme", "corp", "policy", "employe", "employee", "day", "year", "compan"})


class RerankerService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider = settings.resolved_reranker_provider

    @traceable(name="reranker.rerank", run_type="retriever")
    def rerank(self, query: str, candidates: list[RetrievedChunk], top_k: int | None = None) -> tuple[list[RetrievedChunk], str]:
        if not candidates:
            return [], "none"
        k = top_k or self.settings.rerank_top_k
        if self.provider == "jina" and self.settings.jina_api_key:
            try:
                return self._rerank_jina(query, candidates, k), f"jina:{self.settings.jina_rerank_model}"
            except Exception as exc:
                logger.warning("Jina rerank failed, using local fallback: %s", exc)
        return self._rerank_local(query, candidates, k), "local:stemmed-rrf"

    def _rerank_jina(self, query: str, candidates: list[RetrievedChunk], top_k: int) -> list[RetrievedChunk]:
        docs = [f"{c.chunk.title} — {c.chunk.section_heading}\n{c.chunk.text}" for c in candidates]
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                JINA_URL,
                headers={"Authorization": f"Bearer {self.settings.jina_api_key}"},
                json={"model": self.settings.jina_rerank_model, "query": query, "documents": docs, "top_n": min(top_k, len(candidates))},
            )
            resp.raise_for_status()
            results = resp.json().get("results", [])
        return [
            candidates[int(r["index"])].model_copy(update={"rerank_score": round(float(r.get("relevance_score", 0.0)), 4)})
            for r in results
        ]

    def _rerank_local(self, query: str, candidates: list[RetrievedChunk], top_k: int) -> list[RetrievedChunk]:
        q_tokens = tokenize(query, use_stem=True)
        q_weights = {t: (0.35 if t in _GENERIC_TERMS else 1.0) for t in q_tokens}
        total_w = sum(q_weights.values()) or 1.0
        q_bigrams = {f"{a} {b}" for a, b in itertools.pairwise(q_tokens)}
        max_rrf = max((c.rrf_score for c in candidates), default=1.0) or 1.0

        scored: list[RetrievedChunk] = []
        for cand in candidates:
            head = f"{cand.chunk.title} {cand.chunk.section_heading}"
            body = f"{head} {cand.chunk.text}"
            d_toks = set(tokenize(body, use_stem=True))
            h_toks = set(tokenize(head, use_stem=True))
            d_joined = " ".join(tokenize(body, use_stem=True))

            recall = sum(w for t, w in q_weights.items() if t in d_toks) / total_w
            heading = sum(w for t, w in q_weights.items() if t in h_toks) / total_w
            phrase = (sum(1 for bg in q_bigrams if bg in d_joined) / len(q_bigrams)) if q_bigrams else 0.0
            score = 0.44 * recall + 0.22 * (cand.rrf_score / max_rrf) + 0.16 * heading + 0.12 * phrase + 0.06 * max(0.0, cand.dense_score)
            scored.append(cand.model_copy(update={"rerank_score": round(min(0.99, max(0.0, score)), 4)}))

        scored.sort(key=lambda c: c.rerank_score, reverse=True)
        return scored[:top_k]
