param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [string]$Region = "us-central1",
    [string]$ServiceName = "hr-policy-assistant",
    [string]$Repository = "hr-policy-rag",
    [string]$QdrantUrl = "",
    [string]$ModelArmorTemplateId = ""
)

$ErrorActionPreference = "Stop"
$Image = "$Region-docker.pkg.dev/$ProjectId/$Repository/${ServiceName}:latest"

Write-Host "1/4 Configuring GCP project & enabling APIs..." -ForegroundColor Cyan
gcloud config set project $ProjectId
gcloud services enable `
    run.googleapis.com `
    cloudbuild.googleapis.com `
    artifactregistry.googleapis.com `
    secretmanager.googleapis.com `
    aiplatform.googleapis.com `
    modelarmor.googleapis.com

Write-Host "2/4 Ensuring Artifact Registry repository exists..." -ForegroundColor Cyan
gcloud artifacts repositories create $Repository `
    --repository-format=docker `
    --location=$Region `
    --description="HR Policy RAG container images" 2>$null

Write-Host "3/4 Building & pushing image via Cloud Build..." -ForegroundColor Cyan
gcloud builds submit --tag $Image .

Write-Host "4/4 Deploying to Cloud Run..." -ForegroundColor Cyan
$EnvVars = "APP_ENV=production,AUTH_DEV_BYPASS=false,GCP_PROJECT_ID=$ProjectId,GCP_LOCATION=$Region,QDRANT_URL=$QdrantUrl,MODEL_ARMOR_TEMPLATE_ID=$ModelArmorTemplateId"
gcloud run deploy $ServiceName `
    --image $Image `
    --region $Region `
    --platform managed `
    --memory 2Gi `
    --cpu 2 `
    --port 8080 `
    --service-account "hr-rag-runner@$ProjectId.iam.gserviceaccount.com" `
    --allow-unauthenticated `
    --set-env-vars $EnvVars `
    --set-secrets "GEMINI_API_KEY=gemini-api-key:latest,SESSION_SECRET_KEY=hr-rag-session-secret:latest,GOOGLE_OAUTH_CLIENT_ID=google-oauth-client-id:latest,GOOGLE_OAUTH_CLIENT_SECRET=google-oauth-client-secret:latest"

Write-Host "Deployment complete!" -ForegroundColor Green
