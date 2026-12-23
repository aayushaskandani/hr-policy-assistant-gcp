from __future__ import annotations

import time
import uuid

from langsmith import traceable

from hr_rag.config import Settings
from hr_rag.ingestion.embeddings import EmbeddingService
from hr_rag.llm.memory import SessionMemoryStore
from hr_rag.llm.router import LLMRouter, validate_citation_indices
from hr_rag.retrieval.qdrant_store import QdrantHybridStore
from hr_rag.retrieval.reranker import RerankerService
from hr_rag.schemas import ChatResponse, Citation, RetrievedChunk, UserProfile
from hr_rag.security.model_armor import ModelArmorGuard
from hr_rag.security.scope_guard import ScopeGuard
from hr_rag.security.semantic_cache import SemanticCache


def _to_citations(chunks: list[RetrievedChunk]) -> list[Citation]:
    return [
        Citation(
            index=idx,
            chunk_id=rc.chunk.chunk_id,
            doc_id=rc.chunk.doc_id,
            title=rc.chunk.title,
            source_file=rc.chunk.source_file,
            file_type=rc.chunk.file_type,
            category=rc.chunk.category,
            section_heading=rc.chunk.section_heading,
            page_or_slide=rc.chunk.page_or_slide,
            version=rc.chunk.version,
            effective_date=rc.chunk.effective_date,
            relevance_score=round(rc.rerank_score, 4),
            excerpt=rc.chunk.text if len(rc.chunk.text) <= 420 else rc.chunk.text[:417].rstrip() + "...",
        )
        for idx, rc in enumerate(chunks, start=1)
    ]


class HRPolicyAgent:
    def __init__(
        self,
        settings: Settings,
        embedder: EmbeddingService,
        store: QdrantHybridStore,
        reranker: RerankerService,
        guard: ModelArmorGuard,
        scope_guard: ScopeGuard,
        cache: SemanticCache,
        router: LLMRouter,
        memory: SessionMemoryStore,
    ) -> None:
        self.settings = settings
        self.embedder = embedder
        self.store = store
        self.reranker = reranker
        self.guard = guard
        self.scope_guard = scope_guard
        self.cache = cache
        self.router = router
        self.memory = memory

    @traceable(name="hr_rag.answer", run_type="chain")
    def answer(self, message: str, user: UserProfile, session_id: str | None = None, category_filter: str | None = None) -> ChatResponse:
        t0 = time.perf_counter()
        raw = message.strip()
        sid = self.memory.ensure_session(session_id, user.email, raw)
        history = self.memory.get_history_for_llm(sid, max_turns=self.settings.max_history_turns)

        in_guard = self.guard.sanitize_user_prompt(raw)
        if not in_guard.allowed:
            self.memory.add_message(sid, "user", "[Blocked by security policy]")
            return self._reply(sid, in_guard.reason, [], 0.0, "blocked", in_guard.mode, in_guard.flags, False, "guardrail-blocked", "none", None, t0)

        text = in_guard.sanitized_text or raw
        in_status = "sanitized" if in_guard.action == "sanitize" else "passed"
        self.memory.add_message(sid, "user", text)

        scope = self.scope_guard.check(text, has_history=bool(history))
        if not scope.in_scope:
            return self._reply(sid, scope.reason, [], 0.0, "out_of_scope", in_guard.mode, ["out_of_scope"], False, "scope-gate", "none", None, t0)

        if scope.category == "greeting":
            hi = f"Hello {user.name.split()[0]}! Ask me about PTO, parental leave, remote work, stipends, travel expenses, 401(k)/benefits, or AI & conduct guidelines — every answer is source-cited."
            return self._reply(sid, hi, [], 1.0, in_status, in_guard.mode, in_guard.flags, False, "greeting-fastpath", "none", None, t0)

        effective = self.router.rewrite_followup_query(text, history)
        rewritten = effective if effective != text else None

        dense_q = self.embedder.embed_dense(effective)
        if cached := self.cache.lookup(dense_q, category_filter=category_filter, department=user.department):
            return self._reply(sid, cached.answer, cached.citations, cached.confidence, in_status, in_guard.mode, in_guard.flags, True, cached.model_used, cached.reranker_used, rewritten, t0)

        candidates = self.store.hybrid_search(dense_q, self.embedder.embed_sparse(effective), top_k=self.settings.retrieval_top_k, category=category_filter)
        reranked, reranker_used = self.reranker.rerank(effective, candidates, top_k=self.settings.rerank_top_k)
        top_score = reranked[0].rerank_score if reranked else 0.0

        if not reranked or top_score < self.settings.min_relevance_score:
            msg = "I couldn't find a sufficiently relevant HR policy section for that question. Try rephrasing or contact **hr@acme.corp**."
            return self._reply(sid, msg, [], round(top_score, 4), in_status, in_guard.mode, in_guard.flags, False, "low-confidence-decline", reranker_used, rewritten, t0)

        answer, model_used = self.router.generate_grounded_answer(effective, reranked, history)
        out_guard = self.guard.sanitize_model_response(answer)
        final_ans = out_guard.sanitized_text if out_guard.allowed else "The answer was withheld by our output security guardrail. Please contact HR."
        flags = list(dict.fromkeys([*in_guard.flags, *out_guard.flags]))
        status = "blocked" if not out_guard.allowed else ("sanitized" if "sanitize" in (in_guard.action, out_guard.action) else "passed")

        citations = validate_citation_indices(final_ans, _to_citations(reranked))
        confidence = round(min(0.99, top_score), 4)
        if out_guard.allowed:
            self.cache.store(effective, dense_q, final_ans, citations, confidence, model_used, reranker_used, category_filter, user.department)

        return self._reply(sid, final_ans, citations, confidence, status, out_guard.mode if out_guard.flags else in_guard.mode, flags, False, model_used, reranker_used, rewritten, t0)

    def _reply(
        self,
        sid: str,
        answer: str,
        citations: list[Citation],
        confidence: float,
        guardrail_status: str,
        guardrail_mode: str,
        guardrail_flags: list[str],
        cache_hit: bool,
        model_used: str,
        reranker_used: str,
        rewritten_query: str | None,
        t0: float,
    ) -> ChatResponse:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        mid = str(uuid.uuid4())
        meta = {
            "confidence": confidence,
            "guardrail_status": guardrail_status,
            "guardrail_mode": guardrail_mode,
            "guardrail_flags": guardrail_flags,
            "cache_hit": cache_hit,
            "model_used": model_used,
            "reranker_used": reranker_used,
            "retrieval_mode": "hybrid_rrf",
            "rewritten_query": rewritten_query,
            "latency_ms": latency_ms,
        }
        self.memory.add_message(sid, "assistant", answer, citations=citations, metadata=meta, message_id=mid)
        return ChatResponse(session_id=sid, message_id=mid, answer=answer, citations=citations, **meta)  # type: ignore[arg-type]
