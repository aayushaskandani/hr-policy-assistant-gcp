# Enterprise HR Policy RAG Assistant (GCP)

**Live Demo:** https://hr-policy-assistant-j5vp.onrender.com *(first request after idle may take ~45–60s to wake on Render's free tier)*

Production-grade HR Policy Assistant delivering **accurate, source-cited answers** across company policy documents (**PDF, DOCX, PPTX, MD, TXT**). Combines **hybrid dense + sparse BM25 (`Modifier.IDF`) retrieval in Qdrant**, **Jina cross-encoder reranking**, **Google Cloud Model Armor guardrails** (with local fallback), **semantic caching**, **LiteLLM high-availability routing**, **LangSmith tracing**, **Google OAuth 2.0 + Secret Manager**, and **serverless container deployment** managed with **`uv`**.

> **Live demo vs. GCP production mode:** The public demo runs on **Render Free** (`512 MB` RAM, embedded Qdrant, `gemini-embedding-001`, Jina Reranker v2, `gemini-3.5-flash-lite`, LangSmith tracing, local prompt-injection/PII guardrails, and demo access without OAuth). Full **Google Cloud Run**, **Secret Manager**, **Google OAuth 2.0**, **Qdrant Cloud**, **Terraform**, and **Model Armor** configs are included and swap in via environment variables.

## Architecture

```mermaid
flowchart LR
    U[Employee Browser] -->|Google OAuth 2.0| UI[React / Vite SPA]
    UI --> API[FastAPI on Cloud Run]
    API --> MA[Model Armor Guardrail<br/>+ PII Redaction]
    MA --> SG[HR Scope Gate]
    SG --> SC[Semantic Cache<br/>Version-Invalidated]
    SC -->|Miss| QR[Qdrant Hybrid Search<br/>Dense + Sparse BM25 RRF]
    QR --> RK[Jina Cross-Encoder<br/>Reranker]
    RK --> LR[LiteLLM HA Router<br/>Gemini → OpenAI / Anthropic]
    LR --> OG[Output Guardrail<br/>+ Citation Verifier]
    OG --> UI
    API --> MEM[(SQLite Session Memory)]
    API -.-> LS[LangSmith Tracing & Evals]
    API -.-> SM[GCP Secret Manager]
```

## Project Structure

```text
├── pyproject.toml                 # uv-managed backend dependencies
├── Dockerfile                     # Multi-stage non-root build (React + uv FastAPI)
├── docker-compose.yml             # Local app + Qdrant server stack
├── render.yaml                    # Free-tier Render Blueprint (live demo)
├── cloudbuild.yaml                # Cloud Build → Artifact Registry → Cloud Run
├── .github/workflows/ci.yml       # CI: ruff, pytest, React build, Docker build
├── deploy/
│   ├── deploy_cloud_run.ps1       # PowerShell Cloud Run deploy script
│   ├── deploy_cloud_run.sh        # Bash Cloud Run deploy script
│   └── main.tf                    # Terraform skeleton (SA, Secrets, GCS, AR)
├── data/
│   ├── policies/                  # Drop-in HR policy docs (PDF/DOCX/PPTX)
│   └── eval/golden_dataset.json   # Accuracy & adversarial guardrail eval suite
├── scripts/
│   ├── generate_sample_docs.py    # Generates realistic synthetic Acme HR policies
│   ├── ingest.py                  # Incremental/force CLI ingestion into Qdrant
│   └── evaluate.py                # Automated eval runner + report writer
├── src/hr_rag/
│   ├── main.py                    # FastAPI server + SPA hosting
│   ├── config.py                  # Typed settings + GCP Secret Manager loader
│   ├── auth.py                    # Google OAuth 2.0 OIDC + safe dev bypass
│   ├── ingestion/                 # PDF/DOCX/PPTX parsers, chunker, embeddings, pipeline
│   ├── retrieval/                 # Qdrant hybrid RRF store & Jina reranker
│   ├── security/                  # Model Armor adapter, scope guard, semantic cache
│   ├── llm/                       # LiteLLM router/fallback & SQLite session memory
│   ├── agent/                     # Full RAG orchestration service
│   └── evals/                     # Evaluation metrics runner
├── frontend/                      # React + Vite + TypeScript + Tailwind chat UI
└── tests/                         # Unit, retrieval, security, router & API tests
```

## Quick Start (Local)

### 1. Install backend dependencies & generate sample HR docs

```powershell
uv sync --extra dev
uv run python scripts/generate_sample_docs.py
```

Copy `.env.example` to `.env` (optional — add `GEMINI_API_KEY`, `JINA_API_KEY`, etc. whenever ready):

```powershell
Copy-Item .env.example .env
```

### 2. Run backend API (auto-ingests sample policies into local Qdrant)

```powershell
uv run uvicorn hr_rag.main:app --reload --port 8000
```

### 3. Run React frontend (in a second terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** to chat with inline citations, inspect the **Sources** drawer, filter by policy category, test the **Security Guardrail** starter prompt, or upload your own HR policy files via **Policies → Upload Policy**.

### 4. Run evaluation & tests

```powershell
uv run pytest
uv run python scripts/evaluate.py
```

### 5. Run everything via Docker Compose (with Qdrant server)

```powershell
docker compose up --build
```

Open **http://localhost:8000** (and Qdrant dashboard at **http://localhost:6333/dashboard**).

## Enabling Live External Services

| Service | Env Vars to Set |
| --- | --- |
| **Gemini (AI Studio)** | `GEMINI_API_KEY=...` (auto-enables `gemini-embedding-001` + `gemini/gemini-3.6-flash`) |
| **Vertex AI** | `VERTEXAI_PROJECT=...`, `VERTEXAI_LOCATION=us-central1` + GCP ADC |
| **LiteLLM Fallbacks** | `OPENAI_API_KEY=...` and/or `ANTHROPIC_API_KEY=...` |
| **Jina Reranker** | `JINA_API_KEY=...` |
| **Qdrant Cloud / Server** | `QDRANT_URL=https://...`, `QDRANT_API_KEY=...` |
| **Google Model Armor** | `MODEL_ARMOR_ENABLED=true`, `GCP_PROJECT_ID=...`, `MODEL_ARMOR_TEMPLATE_ID=...` |
| **Google OAuth 2.0** | `AUTH_DEV_BYPASS=false`, `GOOGLE_OAUTH_CLIENT_ID=...`, `GOOGLE_OAUTH_CLIENT_SECRET=...`, `GOOGLE_OAUTH_REDIRECT_URI=https://<url>/api/auth/callback` |
| **LangSmith Tracing** | `LANGCHAIN_TRACING_V2=true`, `LANGCHAIN_API_KEY=...`, `LANGCHAIN_PROJECT=hr-policy-rag`, optional `LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com` |

## Deploying to Google Cloud Run (Optional)

1. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) and authenticate (`gcloud auth login`).
2. Provision IAM service account, Secret Manager secrets, Artifact Registry, and optional GCS bucket (see `deploy/main.tf`).
3. Populate your secrets in Secret Manager (`gemini-api-key`, `hr-rag-session-secret`, `google-oauth-client-id`, `google-oauth-client-secret`, etc.).
4. Deploy with PowerShell or Bash:

```powershell
.\deploy\deploy_cloud_run.ps1 -ProjectId "YOUR_GCP_PROJECT_ID" -Region "us-central1"
```

```bash
./deploy/deploy_cloud_run.sh YOUR_GCP_PROJECT_ID us-central1
```

> **Production safety guard:** The app refuses to start when `APP_ENV=production` if `AUTH_DEV_BYPASS=true` or if `SESSION_SECRET_KEY` is still the default placeholder.
