"""Shared pytest fixtures using in-memory Qdrant and temp SQLite storage."""

from __future__ import annotations

import os
from pathlib import Path

os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"

import pytest
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient

from hr_rag.config import Settings
from hr_rag.main import AppContainer, build_container, create_app


@pytest.fixture(scope="session")
def policies_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "policies"


@pytest.fixture()
def test_settings(tmp_path: Path, policies_dir: Path) -> Settings:
    return Settings(
        app_env="development",
        policies_dir=policies_dir,
        auto_ingest_on_startup=False,
        qdrant_url="",
        qdrant_path=tmp_path / "qdrant",
        qdrant_collection="test_hr_policies",
        embedding_provider="local",
        embedding_dim=384,
        reranker_provider="local",
        gemini_api_key="",
        openai_api_key="",
        anthropic_api_key="",
        vertexai_project="",
        allow_offline_fallback=True,
        model_armor_enabled=False,
        semantic_cache_enabled=True,
        semantic_cache_threshold=0.92,
        session_db_path=tmp_path / "sessions.db",
        auth_dev_bypass=True,
        session_secret_key="unit-test-secret-key",
        langchain_tracing_v2=False,
    )


@pytest.fixture()
def container(test_settings: Settings) -> AppContainer:
    mem_qdrant = QdrantClient(":memory:")
    c = build_container(test_settings, qdrant_client=mem_qdrant)
    report = c.pipeline.run(force_reindex=True)
    c.cache.set_corpus_version(report.corpus_version)
    return c


@pytest.fixture()
def client(test_settings: Settings, container: AppContainer) -> TestClient:
    app = create_app(settings=test_settings, container=container)
    return TestClient(app)
