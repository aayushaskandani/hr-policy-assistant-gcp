# =============================================================================
# Stage 1: Build React/Vite frontend static assets
# =============================================================================
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# =============================================================================
# Stage 2: Resolve Python environment with uv
# =============================================================================
FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim AS backend-builder
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
WORKDIR /app

COPY pyproject.toml uv.lock* README.md ./
COPY src/ ./src/
RUN uv sync --frozen --no-dev --no-editable

# =============================================================================
# Stage 3: Minimal non-root runtime image for Google Cloud Run
# =============================================================================
FROM python:3.11-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MALLOC_ARENA_MAX=2 \
    LITELLM_LOCAL_MODEL_COST_MAP=True \
    PATH="/app/.venv/bin:$PATH" \
    PORT=8080 \
    HOST=0.0.0.0 \
    APP_ENV=production \
    FRONTEND_DIST_DIR=/app/frontend/dist

WORKDIR /app

# Create non-root user
RUN useradd --create-home --shell /bin/bash appuser

COPY --from=backend-builder --chown=appuser:appuser /app/.venv /app/.venv
COPY --chown=appuser:appuser data/policies /app/data/policies
COPY --chown=appuser:appuser data/eval /app/data/eval
COPY --chown=appuser:appuser scripts /app/scripts
COPY --from=frontend-builder --chown=appuser:appuser /app/frontend/dist /app/frontend/dist

RUN mkdir -p /app/data/qdrant_local && chown -R appuser:appuser /app/data
USER appuser

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\",\"8080\")}/healthz')"

CMD ["sh", "-c", "exec uvicorn hr_rag.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
