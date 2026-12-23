from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class PolicyChunk(BaseModel):
    chunk_id: str
    doc_id: str
    source_file: str
    file_type: Literal["pdf", "docx", "pptx", "txt", "md"]
    title: str
    category: str
    version: str = "1.0"
    effective_date: str = ""
    page_or_slide: int = 1
    section_heading: str = "General"
    chunk_index: int = 0
    text: str
    content_hash: str
    doc_hash: str


class RetrievedChunk(BaseModel):
    chunk: PolicyChunk
    dense_score: float = 0.0
    sparse_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float = 0.0


class Citation(BaseModel):
    index: int
    chunk_id: str
    doc_id: str
    title: str
    source_file: str
    file_type: str
    category: str
    section_heading: str
    page_or_slide: int
    version: str
    effective_date: str
    relevance_score: float
    excerpt: str


class GuardrailResult(BaseModel):
    allowed: bool
    mode: Literal["gcp_model_armor", "local_fallback"] = "local_fallback"
    action: Literal["allow", "sanitize", "block"] = "allow"
    sanitized_text: str = ""
    flags: list[str] = Field(default_factory=list)
    reason: str = ""


class ScopeCheckResult(BaseModel):
    in_scope: bool
    category: str = "hr_policy"
    reason: str = ""


class UserProfile(BaseModel):
    email: str
    name: str
    department: str = "All"
    picture: str | None = None
    auth_mode: Literal["google_oauth", "dev_bypass"] = "dev_bypass"


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    session_id: str | None = None
    category_filter: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    message_id: str
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    confidence: float = 0.0
    guardrail_status: Literal["passed", "sanitized", "blocked", "out_of_scope"] = "passed"
    guardrail_mode: str = "local_fallback"
    guardrail_flags: list[str] = Field(default_factory=list)
    cache_hit: bool = False
    model_used: str = "unknown"
    reranker_used: str = "local"
    retrieval_mode: str = "hybrid_rrf"
    rewritten_query: str | None = None
    latency_ms: int = 0
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class FeedbackRequest(BaseModel):
    session_id: str
    message_id: str
    rating: Literal["up", "down"]
    comment: str = ""


class SessionSummary(BaseModel):
    session_id: str
    title: str
    message_count: int
    updated_at: str


class MessageRecord(BaseModel):
    message_id: str
    role: Literal["user", "assistant"]
    content: str
    citations: list[Citation] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    feedback: str | None = None
    created_at: str


class DocumentSummary(BaseModel):
    doc_id: str
    title: str
    source_file: str
    file_type: str
    category: str
    version: str
    effective_date: str
    chunk_count: int
    doc_hash: str


class IngestionReport(BaseModel):
    scanned_files: int = 0
    indexed_files: int = 0
    skipped_unchanged: int = 0
    deleted_stale_docs: int = 0
    total_chunks_upserted: int = 0
    corpus_version: str = ""
    errors: list[str] = Field(default_factory=list)
    duration_ms: int = 0
