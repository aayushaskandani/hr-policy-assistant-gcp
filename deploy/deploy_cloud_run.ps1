param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [string]$Region = "us-central1",
    [string]$ServiceName = "hr-policy-assistant",
    [string]$Repository = "hr-policy-rag",
    [string]$QdrantUrl = "",
    [string]$ModelArmorTemplateId = "",
    [string]$LangSmithEndpoint = "https://aws.api.smith.langchain.com"
)

$ErrorActionPreference = "Stop"
$Image = "$Region-docker.pkg.dev/$ProjectId/$Repository/${ServiceName}:latest"
$ServiceAccount = "hr-rag-runner@$ProjectId.iam.gserviceaccount.com"

Write-Host "1/5 Configuring GCP project ($ProjectId) & enabling APIs..." -ForegroundColor Cyan
gcloud config set project $ProjectId
gcloud services enable `
    run.googleapis.com `
    cloudbuild.googleapis.com `
    artifactregistry.googleapis.com `
    secretmanager.googleapis.com `
    aiplatform.googleapis.com

if ($ModelArmorTemplateId) {
    gcloud services enable modelarmor.googleapis.com
}

Write-Host "2/5 Ensuring runtime service account & Artifact Registry repo..." -ForegroundColor Cyan
$saExists = gcloud iam service-accounts list --filter="email:$ServiceAccount" --format="value(email)"
if (-not $saExists) {
    gcloud iam service-accounts create hr-rag-runner --display-name="HR Policy RAG Cloud Run SA"
}
gcloud projects add-iam-policy-binding $ProjectId `
    --member="serviceAccount:$ServiceAccount" `
    --role="roles/secretmanager.secretAccessor" `
    --condition=None | Out-Null

gcloud artifacts repositories describe $Repository --location=$Region 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    gcloud artifacts repositories create $Repository `
        --repository-format=docker `
        --location=$Region `
        --description="HR Policy RAG container images"
}

Write-Host "3/5 Building & pushing container image via Cloud Build..." -ForegroundColor Cyan
gcloud builds submit --tag $Image .

Write-Host "4/5 Detecting configured Secret Manager secrets..." -ForegroundColor Cyan
$SecretMappings = [ordered]@{
    GEMINI_API_KEY             = "gemini-api-key"
    SESSION_SECRET_KEY         = "hr-rag-session-secret"
    JINA_API_KEY               = "jina-api-key"
    QDRANT_API_KEY             = "qdrant-api-key"
    LANGCHAIN_API_KEY          = "langchain-api-key"
    GOOGLE_OAUTH_CLIENT_ID     = "google-oauth-client-id"
    GOOGLE_OAUTH_CLIENT_SECRET = "google-oauth-client-secret"
}
$ExistingSecrets = @(gcloud secrets list --format="value(name)" | ForEach-Object { ($_ -split "/")[-1] })
$BoundSecrets = @()
foreach ($entry in $SecretMappings.GetEnumerator()) {
    if ($ExistingSecrets -contains $entry.Value) {
        $BoundSecrets += "$($entry.Key)=$($entry.Value):latest"
    }
}
if (-not ($ExistingSecrets -contains "gemini-api-key") -or -not ($ExistingSecrets -contains "hr-rag-session-secret")) {
    throw "Required secrets 'gemini-api-key' and 'hr-rag-session-secret' must exist in Secret Manager first."
}

$ArmorEnabled = if ($ModelArmorTemplateId) { "true" } else { "false" }
$EnvList = @(
    "APP_ENV=production",
    "AUTH_DEV_BYPASS=false",
    "GCP_PROJECT_ID=$ProjectId",
    "GCP_LOCATION=$Region",
    "QDRANT_URL=$QdrantUrl",
    "QDRANT_PATH=/app/data/qdrant_local",
    "SESSION_DB_PATH=/app/data/sessions.db",
    "MODEL_ARMOR_ENABLED=$ArmorEnabled",
    "MODEL_ARMOR_TEMPLATE_ID=$ModelArmorTemplateId"
)
if ($ExistingSecrets -contains "langchain-api-key") {
    $EnvList += "LANGCHAIN_TRACING_V2=true"
    $EnvList += "LANGCHAIN_PROJECT=hr-policy-rag"
    $EnvList += "LANGSMITH_ENDPOINT=$LangSmithEndpoint"
}

Write-Host "5/5 Deploying to Cloud Run..." -ForegroundColor Cyan
gcloud run deploy $ServiceName `
    --image $Image `
    --region $Region `
    --platform managed `
    --memory 2Gi `
    --cpu 2 `
    --port 8080 `
    --min-instances 0 `
    --max-instances 3 `
    --timeout 120 `
    --service-account $ServiceAccount `
    --allow-unauthenticated `
    --set-env-vars ($EnvList -join ",") `
    --set-secrets ($BoundSecrets -join ",")

$Url = gcloud run services describe $ServiceName --region $Region --format="value(status.url)"
Write-Host "`nDeployment complete! Live URL: $Url" -ForegroundColor Green
Write-Host "Next: add '$Url/api/auth/callback' to your Google OAuth 2.0 Authorized Redirect URIs." -ForegroundColor Yellow
