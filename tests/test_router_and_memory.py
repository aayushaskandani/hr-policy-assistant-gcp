"""Tests for LiteLLM router fallback behavior, SQLite memory, and production auth guards."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from hr_rag.config import Settings
from hr_rag.llm.memory import SessionMemoryStore
from hr_rag.llm.router import LLMRouter
from hr_rag.schemas import PolicyChunk, RetrievedChunk


def test_production_rejects_dev_bypass() -> None:
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            auth_dev_bypass=True,
            session_secret_key="a-very-strong-random-production-secret",
        )


def test_router_extractive_fallback_produces_citations(test_settings: Settings) -> None:
    router = LLMRouter(test_settings)
    chunk = PolicyChunk(
        chunk_id="c1",
        doc_id="d1",
        source_file="leave_policy.pdf",
        file_type="pdf",
        title="Leave Policy",
        category="Leave & Time Off",
        page_or_slide=1,
        section_heading="Carry-Over",
        text="Employees may carry over up to 5 unused PTO days into the next calendar year.",
        content_hash="abc",
        doc_hash="def",
    )
    ans, model_used = router.generate_grounded_answer(
        query="How many PTO days can carry over?",
        context_chunks=[RetrievedChunk(chunk=chunk, rerank_score=0.9)],
        history=[],
    )
    assert model_used == "local-extractive-fallback"
    assert "5 unused PTO days" in ans
    assert "[1]" in ans


def test_session_memory_isolation_and_feedback(tmp_path: Path) -> None:
    mem = SessionMemoryStore(tmp_path / "mem.db")
    sid = mem.ensure_session("s1", "alice@acme.corp", "What is PTO?")
    msg = mem.add_message(sid, "assistant", "18 days/year.")
    assert mem.get_messages(sid, "alice@acme.corp") is not None
    # Another user cannot read Alice's session
    assert mem.get_messages(sid, "bob@acme.corp") is None
    assert mem.save_feedback(sid, msg.message_id, "alice@acme.corp", "up", "Great!") is True
    assert mem.delete_session(sid, "alice@acme.corp") is True
