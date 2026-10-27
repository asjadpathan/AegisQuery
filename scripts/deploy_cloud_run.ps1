<#
.SYNOPSIS
    AegisQuery - Google Cloud Run Deployment Script (PowerShell / Windows)

.DESCRIPTION
    Deploys the AegisQuery multi-agent governance service to Google Cloud Run:
    - 2 GiB Memory, 2 vCPU allocation for CPU ML inference
    - Autoscaling max-instances cap of 5 (cost control per PRD)
    - Secret Manager integration for JWT_SECRET
    - Cloud SQL PostgreSQL connection configuration
#>

param (
    [string]$ProjectId = $env:GCP_PROJECT_ID,
    [string]$Region = "us-central1",
    [string]$ServiceName = "aegisquery-api",
    [string]$ArtifactRepo = "aegisquery-repo",
    [string]$CloudSqlInstance = ""
)

$ErrorActionPreference = "Stop"

if (-not $ProjectId) {
    Write-Error "Please specify -ProjectId or set GCP_PROJECT_ID environment variable."
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " AegisQuery Cloud Run Deployment (PowerShell)" -ForegroundColor Cyan
Write-Host " Project:   $ProjectId"
Write-Host " Region:    $Region"
Write-Host " Service:   $ServiceName"
Write-Host "============================================================" -ForegroundColor Cyan

$ImageUri = "${Region}-docker.pkg.dev/${ProjectId}/${ArtifactRepo}/${ServiceName}:latest"

# 1. Build and push image
Write-Host "[1/3] Building container image via Google Cloud Build..." -ForegroundColor Yellow
gcloud builds submit `
    --project=$ProjectId `
    --tag=$ImageUri `
    -f docker/Dockerfile .

# 2. Deploy to Cloud Run
Write-Host "[2/3] Deploying service to Google Cloud Run..." -ForegroundColor Yellow

$DeployArgs = @(
    "run", "deploy", $ServiceName,
    "--project=$ProjectId",
    "--region=$Region",
    "--image=$ImageUri",
    "--platform=managed",
    "--allow-unauthenticated",
    "--memory=2Gi",
    "--cpu=2",
    "--concurrency=80",
    "--min-instances=0",
    "--max-instances=5",
    "--timeout=300",
    "--port=8000",
    "--set-env-vars=APP_ENV=prod,LLM_PROVIDER=mock",
    "--update-secrets=JWT_SECRET=aegisquery-jwt-secret:latest"
)

if ($CloudSqlInstance) {
    $DeployArgs += "--add-cloudsql-instances=$CloudSqlInstance"
    $DeployArgs += "--set-env-vars=DB_URL=postgresql+psycopg2://postgres@/aegisquery?host=/cloudsql/$CloudSqlInstance"
}

& gcloud @DeployArgs

# 3. Retrieve service URL
$ServiceUrl = gcloud run services describe $ServiceName --project=$ProjectId --region=$Region --format="value(status.url)"

Write-Host "============================================================" -ForegroundColor Green
Write-Host "[3/3] Deployment Successful!" -ForegroundColor Green
Write-Host "Service URL:  $ServiceUrl"
Write-Host "Healthcheck:  $ServiceUrl/health"
Write-Host "OpenAPI Docs: $ServiceUrl/docs"
Write-Host "============================================================" -ForegroundColor Green
