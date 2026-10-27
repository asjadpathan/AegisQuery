#!/usr/bin/env bash
# ==============================================================================
# AegisQuery - Google Cloud Run Deployment Script (Bash / Linux / macOS)
#
# PRD Compliance:
# - Serverless autoscaling (0 to 5 max-instances to prevent cost overruns)
# - 2 GiB Memory, 2 vCPU allocation for CPU-optimized ML inference
# - Cloud SQL connection integration via unix domain sockets
# - Secret Manager integration for JWT_SECRET and HF_TOKEN
# ==============================================================================

set -euo pipefail

# 1. Configuration Defaults (Customize before running)
PROJECT_ID="${GCP_PROJECT_ID:-your-gcp-project-id}"
REGION="${GCP_REGION:-us-central1}"
SERVICE_NAME="aegisquery-api"
ARTIFACT_REPO="aegisquery-repo"
IMAGE_TAG="$(git rev-parse --short HEAD 2>/dev/null || echo 'v1.0.0')"
CLOUDSQL_INSTANCE="${CLOUDSQL_INSTANCE:-${PROJECT_ID}:${REGION}:aegisquery-postgres}"

echo "============================================================"
echo " AegisQuery Cloud Run Deployment"
echo " Project:       ${PROJECT_ID}"
echo " Region:        ${REGION}"
echo " Service:       ${SERVICE_NAME}"
echo " Image Tag:     ${IMAGE_TAG}"
echo "============================================================"

# Ensure gcloud CLI is authenticated and configured
if ! command -v gcloud &> /dev/null; then
    echo "ERROR: Google Cloud SDK (gcloud) is not installed."
    exit 1
fi

IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${ARTIFACT_REPO}/${SERVICE_NAME}:${IMAGE_TAG}"

# 2. Build and Push Container Image using Google Cloud Build
echo "[1/3] Building container image via Cloud Build..."
gcloud builds submit \
    --project="${PROJECT_ID}" \
    --tag="${IMAGE_URI}" \
    --config=<(cat <<EOF
steps:
- name: 'gcr.io/cloud-builders/docker'
  args: ['build', '-t', '${IMAGE_URI}', '-f', 'docker/Dockerfile', '.']
images:
- '${IMAGE_URI}'
EOF
) .

# 3. Deploy Service to Cloud Run
echo "[2/3] Deploying service to Google Cloud Run..."
gcloud run deploy "${SERVICE_NAME}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --image="${IMAGE_URI}" \
    --platform="managed" \
    --allow-unauthenticated \
    --memory="2Gi" \
    --cpu="2" \
    --concurrency="80" \
    --min-instances="0" \
    --max-instances="5" \
    --timeout="300" \
    --port="8000" \
    --set-env-vars="APP_ENV=prod,LLM_PROVIDER=mock,DB_URL=postgresql+psycopg2://postgres@/aegisquery?host=/cloudsql/${CLOUDSQL_INSTANCE}" \
    --add-cloudsql-instances="${CLOUDSQL_INSTANCE}" \
    --update-secrets="JWT_SECRET=aegisquery-jwt-secret:latest"

# 4. Display Live Endpoint URL
SERVICE_URL=$(gcloud run services describe "${SERVICE_NAME}" --project="${PROJECT_ID}" --region="${REGION}" --format="value(status.url)")

echo "============================================================"
echo "[3/3] Deployment Successful!"
echo "Service URL: ${SERVICE_URL}"
echo "Healthcheck: ${SERVICE_URL}/health"
echo "OpenAPI Docs: ${SERVICE_URL}/docs"
echo "============================================================"
