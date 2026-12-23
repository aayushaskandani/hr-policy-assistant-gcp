from __future__ import annotations

import logging
from typing import Any

from langsmith import traceable
from qdrant_client import QdrantClient, models

from hr_rag.config import Settings
from hr_rag.schemas import DocumentSummary, PolicyChunk, RetrievedChunk

logger = logging.getLogger(__name__)
DENSE_VEC, SPARSE_VEC = "dense", "sparse"


class QdrantHybridStore:
    def __init__(self, settings: Settings, client: QdrantClient | None = None) -> None:
        self.settings = settings
        self.collection_name = settings.qdrant_collection
        if client is not None:
            self.client = client
        elif settings.qdrant_url:
            self.client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None, timeout=30)
        else:
            settings.qdrant_path.mkdir(parents=True, exist_ok=True)
            self.client = QdrantClient(path=str(settings.qdrant_path))
        self.ensure_collection(settings.embedding_dim)

    def ensure_collection(self, vector_dim: int) -> None:
        if not self.client.collection_exists(self.collection_name):
            self._create_collection(vector_dim)
            return
        info = self.client.get_collection(self.collection_name)
        dense_cfg = info.config.params.vectors.get(DENSE_VEC) if isinstance(info.config.params.vectors, dict) else None
        sparse_cfg = (info.config.params.sparse_vectors or {}).get(SPARSE_VEC)
        if (dense_cfg and dense_cfg.size != vector_dim) or (sparse_cfg and sparse_cfg.modifier != models.Modifier.IDF):
            logger.info("Collection schema changed; recreating %s", self.collection_name)
            self.recreate_collection(vector_dim)

    def recreate_collection(self, vector_dim: int) -> None:
        if self.client.collection_exists(self.collection_name):
            self.client.delete_collection(self.collection_name)
        self._create_collection(vector_dim)

    def _create_collection(self, vector_dim: int) -> None:
        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config={DENSE_VEC: models.VectorParams(size=vector_dim, distance=models.Distance.COSINE)},
            # Native BM25 IDF weighting across the indexed corpus
            sparse_vectors_config={SPARSE_VEC: models.SparseVectorParams(modifier=models.Modifier.IDF)},
        )
        if self.settings.qdrant_url:
            for field in ("doc_id", "category", "source_file"):
                try:
                    self.client.create_payload_index(self.collection_name, field, models.PayloadSchemaType.KEYWORD)
                except Exception:
                    logger.debug("Skipping payload index for %s", field)

    def upsert_chunks(
        self,
        chunks: list[PolicyChunk],
        dense_vectors: list[list[float]],
        sparse_vectors: list[tuple[list[int], list[float]]],
    ) -> None:
        if not chunks:
            return
        self.ensure_collection(len(dense_vectors[0]))
        points = [
            models.PointStruct(
                id=c.chunk_id,
                vector={DENSE_VEC: dv, SPARSE_VEC: models.SparseVector(indices=si, values=sv)},
                payload=c.model_dump(),
            )
            for c, dv, (si, sv) in zip(chunks, dense_vectors, sparse_vectors, strict=True)
        ]
        self.client.upsert(self.collection_name, points=points, wait=True)

    def delete_document(self, doc_id: str) -> None:
        self.client.delete(
            self.collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(must=[models.FieldCondition(key="doc_id", match=models.MatchValue(value=doc_id))])
            ),
            wait=True,
        )

    @traceable(name="qdrant.hybrid_search", run_type="retriever")
    def hybrid_search(
        self,
        dense_query: list[float],
        sparse_query: tuple[list[int], list[float]],
        top_k: int = 20,
        category: str | None = None,
        rrf_k: int = 60,
    ) -> list[RetrievedChunk]:
        q_filter = (
            models.Filter(must=[models.FieldCondition(key="category", match=models.MatchValue(value=category))])
            if category and category.lower() not in ("all", "")
            else None
        )
        dense_hits = self.client.query_points(
            self.collection_name, query=dense_query, using=DENSE_VEC, query_filter=q_filter, limit=top_k, with_payload=True
        ).points

        si, sv = sparse_query
        sparse_hits = (
            self.client.query_points(
                self.collection_name,
                query=models.SparseVector(indices=si, values=sv),
                using=SPARSE_VEC,
                query_filter=q_filter,
                limit=top_k,
                with_payload=True,
            ).points
            if si
            else []
        )

        fused: dict[str, RetrievedChunk] = {}
        for attr, hits in (("dense_score", dense_hits), ("sparse_score", sparse_hits)):
            for rank, hit in enumerate(hits, start=1):
                entry = fused.setdefault(str(hit.id), RetrievedChunk(chunk=PolicyChunk.model_validate(hit.payload)))
                setattr(entry, attr, float(hit.score or 0.0))
                entry.rrf_score += 1.0 / (rrf_k + rank)

        return sorted(fused.values(), key=lambda x: x.rrf_score, reverse=True)[:top_k]

    def _all_payloads(self) -> list[dict[str, Any]]:
        out, offset = [], None
        while True:
            pts, offset = self.client.scroll(self.collection_name, limit=256, offset=offset, with_payload=True)
            out.extend(p.payload for p in pts if p.payload)
            if offset is None:
                return out

    def get_doc_hashes(self) -> dict[str, str]:
        return {str(p["doc_id"]): str(p["doc_hash"]) for p in self._all_payloads() if p.get("doc_id") and p.get("doc_hash")}

    def list_documents(self) -> list[DocumentSummary]:
        grouped: dict[str, dict[str, Any]] = {}
        for p in self._all_payloads():
            doc_id = str(p.get("doc_id", ""))
            if not doc_id:
                continue
            item = grouped.setdefault(
                doc_id,
                {
                    "doc_id": doc_id,
                    "title": p.get("title", "Untitled"),
                    "source_file": p.get("source_file", ""),
                    "file_type": p.get("file_type", "pdf"),
                    "category": p.get("category", "General HR"),
                    "version": p.get("version", "1.0"),
                    "effective_date": p.get("effective_date", ""),
                    "doc_hash": p.get("doc_hash", ""),
                    "chunk_count": 0,
                },
            )
            item["chunk_count"] += 1
        return [DocumentSummary(**d) for d in sorted(grouped.values(), key=lambda x: x["title"].lower())]

    def list_categories(self) -> list[str]:
        return sorted({d.category for d in self.list_documents()})

    def count_chunks(self) -> int:
        try:
            return int(self.client.count(self.collection_name, exact=True).count)
        except Exception:
            return 0
