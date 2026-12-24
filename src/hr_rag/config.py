from __future__ import annotations

import json
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)
DEFAULT_SECRET = "change-me-to-a-long-random-secret-in-production"


def _load_gcp_secrets(project_id: str, secret_map_json: str) -> dict[str, str]:
    mapping: dict[str, str] = json.loads(secret_map_json or "{}")
    if not mapping:
        return {}
    from google.cloud import secretmanager

    client = secretmanager.SecretManagerServiceClient()
    resolved: dict[str, str] = {}
    for env_key, secret_id in mapping.items():
        name = secret_id if "/" in secret_id else f"projects/{project_id}/secrets/{secret_id}/versions/latest"
        resolved[env_key] = client.access_secret_version(request={"name": name}).payload.data.decode().strip()
    return resolved


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "HR Policy Assistant"
    app_env: Literal["development", "staging", "production"] = "development"
    log_level: str = "INFO"
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    policies_dir: Path = Path("./data/policies")
    auto_ingest_on_startup: bool = True

    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_path: Path = Path("./data/qdrant_local")
    qdrant_collection: str = "hr_policies"

    embedding_provider: Literal["auto", "gemini", "local"] = "auto"
    gemini_embedding_model: str = "gemini/gemini-embedding-001"
    embedding_dim: int = 768

    reranker_provider: Literal["auto", "jina", "local"] = "auto"
    jina_api_key: str = ""
    jina_rerank_model: str = "jina-reranker-v2-base-multilingual"
    retrieval_top_k: int = 20
    rerank_top_k: int = 5
    min_relevance_score: float = 0.12

    gemini_api_key: str = ""
    primary_llm_model: str = "gemini/gemini-3.6-flash"
    secondary_llm_model: str = "gemini/gemini-3.5-flash-lite"
    openai_api_key: str = ""
    openai_fallback_model: str = "openai/gpt-4o-mini"
    anthropic_api_key: str = ""
    anthropic_fallback_model: str = "anthropic/claude-3-5-haiku-latest"
    vertexai_project: str = ""
    vertexai_location: str = "us-central1"
    llm_timeout_seconds: int = 30
    llm_max_retries: int = 2
    allow_offline_fallback: bool = True

    model_armor_enabled: bool = False
    gcp_project_id: str = ""
    gcp_location: str = "us-central1"
    model_armor_template_id: str = ""

    semantic_cache_enabled: bool = True
    semantic_cache_threshold: float = 0.92
    semantic_cache_ttl_seconds: int = 3600

    session_db_path: Path = Path("./data/sessions.db")
    max_history_turns: int = 6

    auth_dev_bypass: bool = True
    dev_user_email: str = "alex.morgan@acme.corp"
    dev_user_name: str = "Alex Morgan"
    dev_user_department: str = "Engineering"
    session_secret_key: str = DEFAULT_SECRET
    google_oauth_client_id: str = ""
    google_oauth_client_secret: str = ""
    google_oauth_redirect_uri: str = "http://localhost:8000/api/auth/callback"
    allowed_email_domains: str = ""

    gcp_secret_manager_enabled: bool = False
    secret_manager_map: str = "{}"

    langchain_tracing_v2: bool = False
    langchain_api_key: str = ""
    langchain_project: str = "hr-policy-rag"
    langsmith_endpoint: str = ""

    frontend_dist_dir: Path = Field(default=Path("./frontend/dist"))

    @model_validator(mode="after")
    def _validate_prod(self) -> Settings:
        if self.app_env == "production":
            if self.auth_dev_bypass:
                raise ValueError("AUTH_DEV_BYPASS must be false in production.")
            if not self.session_secret_key or self.session_secret_key == DEFAULT_SECRET:
                raise ValueError("SESSION_SECRET_KEY must be set in production.")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_domain_list(self) -> list[str]:
        return [d.strip().lower().lstrip("@") for d in self.allowed_email_domains.split(",") if d.strip()]

    @property
    def resolved_embedding_provider(self) -> Literal["gemini", "local"]:
        if self.embedding_provider != "auto":
            return self.embedding_provider
        return "gemini" if self.gemini_api_key else "local"

    @property
    def resolved_reranker_provider(self) -> Literal["jina", "local"]:
        if self.reranker_provider != "auto":
            return self.reranker_provider
        return "jina" if self.jina_api_key else "local"

    @property
    def oauth_configured(self) -> bool:
        return bool(self.google_oauth_client_id and self.google_oauth_client_secret)

    def apply_env_exports(self) -> None:
        for key in ("GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "VERTEXAI_PROJECT", "VERTEXAI_LOCATION", "LANGCHAIN_API_KEY", "LANGCHAIN_PROJECT"):
            val = getattr(self, key.lower())
            if val and not os.environ.get(key):
                os.environ[key] = val
        if self.langchain_tracing_v2 and self.langchain_api_key:
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            os.environ["LANGSMITH_TRACING"] = "true"
            os.environ.setdefault("LANGSMITH_API_KEY", self.langchain_api_key)
            os.environ.setdefault("LANGSMITH_PROJECT", self.langchain_project)
            if self.langsmith_endpoint:
                os.environ.setdefault("LANGSMITH_ENDPOINT", self.langsmith_endpoint)
                os.environ.setdefault("LANGCHAIN_ENDPOINT", self.langsmith_endpoint)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    if os.getenv("GCP_SECRET_MANAGER_ENABLED", "false").lower() == "true" and os.getenv("GCP_PROJECT_ID"):
        try:
            for k, v in _load_gcp_secrets(os.environ["GCP_PROJECT_ID"], os.getenv("SECRET_MANAGER_MAP", "{}")).items():
                os.environ.setdefault(k, v)
        except Exception as exc:
            if os.getenv("APP_ENV", "development") == "production":
                raise RuntimeError(f"Failed to load GCP secrets: {exc}") from exc
            logger.warning("Skipping Secret Manager load: %s", exc)
    settings = Settings()
    settings.apply_env_exports()
    return settings
