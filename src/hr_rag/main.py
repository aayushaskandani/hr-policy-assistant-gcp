from __future__ import annotations

import json
import logging
import re
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from hr_rag import __version__
from hr_rag.agent.service import HRPolicyAgent
from hr_rag.auth import OAUTH_STATE_COOKIE, AuthManager
from hr_rag.config import Settings, get_settings
from hr_rag.ingestion.embeddings import EmbeddingService
from hr_rag.ingestion.parsers import SUPPORTED_EXTENSIONS
from hr_rag.ingestion.pipeline import IngestionPipeline
from hr_rag.llm.memory import SessionMemoryStore
from hr_rag.llm.router import LLMRouter
from hr_rag.logging_config import configure_logging, correlation_id_ctx
from hr_rag.retrieval.qdrant_store import QdrantHybridStore
from hr_rag.retrieval.reranker import RerankerService
from hr_rag.schemas import (
    ChatRequest,
    ChatResponse,
    DocumentSummary,
    FeedbackRequest,
    IngestionReport,
    MessageRecord,
    SessionSummary,
    UserProfile,
)
from hr_rag.security.model_armor import ModelArmorGuard
from hr_rag.security.scope_guard import ScopeGuard
from hr_rag.security.semantic_cache import SemanticCache

logger = logging.getLogger(__name__)
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass
class AppContainer:
    settings: Settings
    auth: AuthManager
    embedder: EmbeddingService
    store: QdrantHybridStore
    reranker: RerankerService
    guard: ModelArmorGuard
    scope_guard: ScopeGuard
    cache: SemanticCache
    router: LLMRouter
    memory: SessionMemoryStore
    pipeline: IngestionPipeline
    agent: HRPolicyAgent


def build_container(settings: Settings, qdrant_client: Any = None) -> AppContainer:
    embedder = EmbeddingService(settings)
    store = QdrantHybridStore(settings, client=qdrant_client)
    reranker = RerankerService(settings)
    guard = ModelArmorGuard(settings)
    scope_guard = ScopeGuard()
    cache = SemanticCache(settings.semantic_cache_enabled, settings.semantic_cache_threshold, settings.semantic_cache_ttl_seconds)
    router = LLMRouter(settings)
    memory = SessionMemoryStore(settings.session_db_path)
    pipeline = IngestionPipeline(settings.policies_dir, embedder, store)
    agent = HRPolicyAgent(settings, embedder, store, reranker, guard, scope_guard, cache, router, memory)
    return AppContainer(settings, AuthManager(settings), embedder, store, reranker, guard, scope_guard, cache, router, memory, pipeline, agent)


def create_app(settings: Settings | None = None, container: AppContainer | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level, json_logs=cfg.app_env == "production")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not hasattr(app.state, "container"):
            app.state.container = build_container(cfg)
        if cfg.auto_ingest_on_startup:
            c: AppContainer = app.state.container
            rep = c.pipeline.run()
            c.cache.set_corpus_version(rep.corpus_version)
            logger.info("Ingested %d/%d docs (skipped %d) in %dms", rep.indexed_files, rep.scanned_files, rep.skipped_unchanged, rep.duration_ms)
        yield

    app = FastAPI(title=cfg.app_name, version=__version__, lifespan=lifespan)
    if container is not None:
        app.state.container = container

    app.add_middleware(CORSMiddleware, allow_origins=cfg.cors_origin_list, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def req_id(request: Request, call_next):
        tok = correlation_id_ctx.set(request.headers.get("X-Correlation-ID") or uuid.uuid4().hex[:12])
        try:
            res = await call_next(request)
            res.headers["X-Correlation-ID"] = correlation_id_ctx.get()
            return res
        finally:
            correlation_id_ctx.reset(tok)

    def get_c(request: Request) -> AppContainer:
        return request.app.state.container

    def get_user(request: Request, c: AppContainer = Depends(get_c)) -> UserProfile:
        return c.auth.get_current_user(request)

    @app.get("/healthz", tags=["system"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/readyz", tags=["system"])
    async def readyz(c: AppContainer = Depends(get_c)) -> JSONResponse:
        return JSONResponse({"ready": True, "indexed_chunks": c.store.count_chunks()})

    @app.get("/api/system/status", tags=["system"])
    async def system_status(c: AppContainer = Depends(get_c)) -> dict[str, Any]:
        return {
            "app_name": c.settings.app_name,
            "version": __version__,
            "env": c.settings.app_env,
            "oauth_configured": c.settings.oauth_configured,
            "dev_bypass_enabled": c.settings.auth_dev_bypass and c.settings.app_env != "production",
            "embedding_provider": c.embedder.provider,
            "reranker_provider": c.reranker.provider,
            "model_armor_mode": "gcp_model_armor" if c.guard.gcp_active else "local_fallback",
            "configured_llms": c.router.configured_models or ["local-extractive-fallback"],
            "qdrant_mode": "remote" if c.settings.qdrant_url else "embedded_local",
            "indexed_documents": len(c.store.list_documents()),
            "indexed_chunks": c.store.count_chunks(),
            "cache": c.cache.stats(),
        }

    @app.get("/api/auth/me", response_model=UserProfile, tags=["auth"])
    async def auth_me(user: UserProfile = Depends(get_user)) -> UserProfile:
        return user

    @app.get("/api/auth/login", tags=["auth"])
    async def auth_login(c: AppContainer = Depends(get_c)) -> RedirectResponse:
        url, state = c.auth.build_google_login_url()
        resp = RedirectResponse(url, status_code=status.HTTP_302_FOUND)
        resp.set_cookie(OAUTH_STATE_COOKIE, state, max_age=600, httponly=True, secure=c.settings.app_env == "production", samesite="lax", path="/")
        return resp

    @app.get("/api/auth/callback", tags=["auth"])
    async def auth_callback(request: Request, code: str, state: str, c: AppContainer = Depends(get_c)) -> RedirectResponse:
        if request.cookies.get(OAUTH_STATE_COOKIE) != state:
            raise HTTPException(400, "Invalid OAuth state.")
        user = await c.auth.exchange_code_for_user(code)
        resp = RedirectResponse("/", status_code=status.HTTP_302_FOUND)
        resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
        c.auth.set_session_cookie(resp, user)
        return resp

    @app.post("/api/auth/logout", tags=["auth"])
    async def auth_logout(response: Response, c: AppContainer = Depends(get_c)) -> dict[str, str]:
        c.auth.clear_session_cookie(response)
        return {"status": "logged_out"}

    @app.post("/api/chat", response_model=ChatResponse, tags=["chat"])
    async def chat(body: ChatRequest, user: UserProfile = Depends(get_user), c: AppContainer = Depends(get_c)) -> ChatResponse:
        return c.agent.answer(body.message, user, session_id=body.session_id, category_filter=body.category_filter)

    @app.get("/api/sessions", response_model=list[SessionSummary], tags=["chat"])
    async def list_sessions(user: UserProfile = Depends(get_user), c: AppContainer = Depends(get_c)) -> list[SessionSummary]:
        return c.memory.list_sessions(user.email)

    @app.get("/api/sessions/{session_id}", response_model=list[MessageRecord], tags=["chat"])
    async def get_session(session_id: str, user: UserProfile = Depends(get_user), c: AppContainer = Depends(get_c)) -> list[MessageRecord]:
        if (msgs := c.memory.get_messages(session_id, user.email)) is None:
            raise HTTPException(404, "Session not found.")
        return msgs

    @app.delete("/api/sessions/{session_id}", tags=["chat"])
    async def delete_session(session_id: str, user: UserProfile = Depends(get_user), c: AppContainer = Depends(get_c)) -> dict[str, bool]:
        if not c.memory.delete_session(session_id, user.email):
            raise HTTPException(404, "Session not found.")
        return {"deleted": True}

    @app.post("/api/feedback", tags=["chat"])
    async def feedback(body: FeedbackRequest, user: UserProfile = Depends(get_user), c: AppContainer = Depends(get_c)) -> dict[str, bool]:
        if not c.memory.save_feedback(body.session_id, body.message_id, user.email, body.rating, body.comment):
            raise HTTPException(404, "Message not found.")
        return {"saved": True}

    @app.get("/api/documents", response_model=list[DocumentSummary], tags=["documents"])
    async def list_documents(user: UserProfile = Depends(get_user), c: AppContainer = Depends(get_c)) -> list[DocumentSummary]:
        return c.store.list_documents()

    @app.get("/api/categories", response_model=list[str], tags=["documents"])
    async def list_categories(user: UserProfile = Depends(get_user), c: AppContainer = Depends(get_c)) -> list[str]:
        return c.store.list_categories()

    @app.post("/api/documents/upload", response_model=IngestionReport, tags=["documents"])
    async def upload_document(file: UploadFile = File(...), user: UserProfile = Depends(get_user), c: AppContainer = Depends(get_c)) -> IngestionReport:
        raw_name = Path(file.filename or "").name
        ext = Path(raw_name).suffix.lower()
        if not raw_name or ext not in SUPPORTED_EXTENSIONS:
            raise HTTPException(400, f"Unsupported format '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}")
        data = await file.read()
        if len(data) > 25 * 1024 * 1024:
            raise HTTPException(413, "File exceeds 25 MB limit.")
        c.settings.policies_dir.mkdir(parents=True, exist_ok=True)
        (c.settings.policies_dir / _SAFE_NAME_RE.sub("_", raw_name)).write_bytes(data)
        rep = c.pipeline.run()
        c.cache.set_corpus_version(rep.corpus_version)
        return rep

    @app.post("/api/documents/reindex", response_model=IngestionReport, tags=["documents"])
    async def reindex(force: bool = False, user: UserProfile = Depends(get_user), c: AppContainer = Depends(get_c)) -> IngestionReport:
        rep = c.pipeline.run(force_reindex=force)
        c.cache.set_corpus_version(rep.corpus_version)
        return rep

    @app.get("/api/evals/latest", tags=["evals"])
    async def latest_evals(user: UserProfile = Depends(get_user)) -> dict[str, Any]:
        path = Path("./data/eval/results/latest.json")
        return {"available": True, **json.loads(path.read_text(encoding="utf-8"))} if path.exists() else {"available": False}

    dist = cfg.frontend_dist_dir
    if (dist / "index.html").exists():
        if (dist / "assets").exists():
            app.mount("/assets", StaticFiles(directory=str(dist / "assets")), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(404, "Not found.")
            target = (dist / full_path).resolve()
            if full_path and target.is_file() and dist.resolve() in target.parents:
                return FileResponse(str(target))
            return FileResponse(str(dist / "index.html"))

    return app


app = create_app()
