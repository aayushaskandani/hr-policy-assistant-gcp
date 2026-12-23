from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import numpy as np

from hr_rag.schemas import Citation


@dataclass
class CacheEntry:
    embedding: np.ndarray
    category_filter: str
    department: str
    corpus_version: str
    answer: str
    citations: list[Citation]
    confidence: float
    model_used: str
    reranker_used: str
    created_at: float


def _normalize(vec: list[float]) -> np.ndarray | None:
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    return arr / norm if norm > 0 else None


class SemanticCache:
    def __init__(self, enabled: bool = True, threshold: float = 0.92, ttl_seconds: int = 3600, max_entries: int = 512) -> None:
        self.enabled = enabled
        self.threshold = threshold
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self._entries: list[CacheEntry] = []
        self._lock = threading.Lock()
        self.corpus_version = "initial"

    def set_corpus_version(self, version: str) -> None:
        with self._lock:
            if version and version != self.corpus_version:
                self.corpus_version = version
                self._entries.clear()

    def lookup(self, query_embedding: list[float], category_filter: str | None = None, department: str = "all") -> CacheEntry | None:
        if not self.enabled or (q := _normalize(query_embedding)) is None:
            return None
        cat, dept, now = (category_filter or "").strip().lower(), (department or "all").strip().lower(), time.time()
        best, best_sim = None, self.threshold
        with self._lock:
            self._entries = [e for e in self._entries if now - e.created_at < self.ttl_seconds]
            for e in self._entries:
                if e.corpus_version == self.corpus_version and e.category_filter == cat and e.department == dept and e.embedding.shape == q.shape:
                    sim = float(np.dot(q, e.embedding))
                    if sim >= best_sim:
                        best, best_sim = e, sim
        return best

    def store(
        self,
        query: str,
        query_embedding: list[float],
        answer: str,
        citations: list[Citation],
        confidence: float,
        model_used: str,
        reranker_used: str,
        category_filter: str | None = None,
        department: str = "all",
    ) -> None:
        if not self.enabled or (q := _normalize(query_embedding)) is None:
            return
        entry = CacheEntry(
            embedding=q,
            category_filter=(category_filter or "").strip().lower(),
            department=(department or "all").strip().lower(),
            corpus_version=self.corpus_version,
            answer=answer,
            citations=[c.model_copy(deep=True) for c in citations],
            confidence=confidence,
            model_used=model_used,
            reranker_used=reranker_used,
            created_at=time.time(),
        )
        with self._lock:
            if len(self._entries) >= self.max_entries:
                self._entries.pop(0)
            self._entries.append(entry)

    def stats(self) -> dict[str, int | str | bool | float]:
        with self._lock:
            return {"enabled": self.enabled, "entries": len(self._entries), "threshold": self.threshold, "corpus_version": self.corpus_version}
