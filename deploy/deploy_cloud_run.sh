#!/usr/bin/env bash
set -euo pipefail

PROJECT_ID="${1:?Usage: ./deploy_cloud_run.sh <GCP_PROJECT_ID> [REGION] [QDRANT_URL] [MODEL_ARMOR_TEMPLATE_ID]}"
REGION="${2:-us-central1}"
QDRANT_URL="${3:-}"
MODEL_ARMOR_TEMPLATE_ID="${4:-}"
REPO="hr-policy-rag"
SERVICE="hr-policy-assistant"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/${SERVICE}:latest"

gcloud config set project "${PROJECT_ID}"
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com \
  aiplatform.googleapis.com \
  modelarmor.googleapis.com

gcloud artifacts repositories describe "${REPO}" --location="${REGION}" >/dev/null 2>&1 || \
  gcloud artifacts repositories create "${REPO}" \
    --repository-format=docker \
    --location="${REGION}" \
    --description="HR Policy RAG container images"

gcloud builds submit --tag "${IMAGE}" .

gcloud run deploy "${SERVICE}" \
  --image "${IMAGE}" \
  --region "${REGION}" \
  --platform managed \
  --memory 2Gi \
  --cpu 2 \
  --port 8080 \
  --service-account "hr-rag-runner@${PROJECT_ID}.iam.gserviceaccount.com" \
  --allow-unauthenticated \
  --set-env-vars "APP_ENV=production,AUTH_DEV_BYPASS=false,GCP_PROJECT_ID=${PROJECT_ID},GCP_LOCATION=${REGION},QDRANT_URL=${QDRANT_URL},MODEL_ARMOR_TEMPLATE_ID=${MODEL_ARMOR_TEMPLATE_ID}" \
  --set-secrets "GEMINI_API_KEY=gemini-api-key:latest,SESSION_SECRET_KEY=hr-rag-session-secret:latest,GOOGLE_OAUTH_CLIENT_ID=google-oauth-client-id:latest,GOOGLE_OAUTH_CLIENT_SECRET=google-oauth-client-secret:latest"
