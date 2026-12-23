from __future__ import annotations

import hashlib
import itertools
import logging
import math
import re
from collections import Counter

import numpy as np

from hr_rag.config import Settings

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)?")
_STOPWORDS = frozenset(
    {
        "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
        "have", "has", "had", "not", "but", "what", "when", "where", "which", "who",
        "will", "would", "can", "could", "should", "may", "might", "into", "your",
        "our", "their", "its", "they", "them", "you", "all", "any", "per", "about",
        "does", "did", "how", "many", "much", "also", "been", "being", "than", "then",
        "there", "here", "such", "other", "more", "most", "some", "only", "very",
    }
)
_SUFFIXES = ("ations", "ation", "ment", "ness", "ing", "ers", "ies", "ied", "ed", "ly", "es", "s")


def stem(word: str) -> str:
    """Lightweight suffix stemmer so e.g. remote/remotely and reimbursed/reimbursement align."""
    if len(word) <= 4 or word.isdigit():
        return word
    for suf in _SUFFIXES:
        if word.endswith(suf) and len(word) - len(suf) >= 3:
            base = word[: -len(suf)]
            return base + "y" if suf in ("ies", "ied") else base
    return word


def tokenize(text: str, use_stem: bool = False) -> list[str]:
    tokens = [t for t in _TOKEN_RE.findall(text.lower()) if len(t) > 1 and t not in _STOPWORDS]
    return [stem(t) for t in tokens] if use_stem else tokens


def _hash_idx(token: str, mod: int) -> int:
    return int.from_bytes(hashlib.blake2b(token.encode(), digest_size=8).digest(), "little") % mod


def encode_sparse_bm25(text: str, k1: float = 1.5, b: float = 0.75, avg_len: float = 120.0) -> tuple[list[int], list[float]]:
    """Qdrant sparse vector using stemmed BM25 term-frequency saturation + bigrams."""
    tokens = tokenize(text, use_stem=True)
    if not tokens:
        return [], []
    counts, dl = Counter(tokens), len(tokens)
    weights: dict[int, float] = {}

    for term, tf in counts.items():
        idx = _hash_idx(term, 1_000_003)
        weights[idx] = weights.get(idx, 0.0) + (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * dl / avg_len))

    for a, c in itertools.pairwise(tokens):
        idx = _hash_idx(f"{a}_{c}", 1_000_003)
        weights[idx] = weights.get(idx, 0.0) + 0.65

    items = sorted(weights.items())
    return [i for i, _ in items], [round(float(w), 5) for _, w in items]


def _local_dense(text: str, dim: int) -> list[float]:
    vec = np.zeros(dim, dtype=np.float32)
    tokens = tokenize(text, use_stem=True)
    for term, tf in Counter(tokens).items():
        h = hashlib.blake2b(term.encode(), digest_size=8).digest()
        vec[int.from_bytes(h[:4], "little") % dim] += (1.0 if h[4] & 1 == 0 else -1.0) * (1.0 + math.log(tf))
    norm = float(np.linalg.norm(vec))
    return (vec / norm).tolist() if norm > 0 else vec.tolist()


class EmbeddingService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider = settings.resolved_embedding_provider
        self.dim = settings.embedding_dim

    def embed_dense_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self.provider == "gemini" and self.settings.gemini_api_key:
            try:
                import litellm

                resp = litellm.embedding(
                    model=self.settings.gemini_embedding_model,
                    input=texts,
                    api_key=self.settings.gemini_api_key,
                    dimensions=self.dim,
                )
                vecs = [item["embedding"] for item in resp.data]
                if vecs:
                    self.dim = len(vecs[0])
                return vecs
            except Exception as exc:
                logger.warning("Gemini embedding failed, using local fallback: %s", exc)
        return [_local_dense(t, self.dim) for t in texts]

    def embed_dense(self, text: str) -> list[float]:
        return self.embed_dense_batch([text])[0]

    def embed_sparse(self, text: str) -> tuple[list[int], list[float]]:
        return encode_sparse_bm25(text)
