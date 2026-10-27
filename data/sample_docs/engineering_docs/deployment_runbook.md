# Production Deployment Runbook

## 1. Deployment Strategy
All production microservices deploy using Blue/Green deployments on Google Cloud Run and Kubernetes clusters. 

## 2. Pre-Deployment Verification Checklist
1. All GitHub Actions CI checks green (linting, tests, security scan).
2. Database migration dry-run completed on staging replica.
3. Rollback trigger thresholds verified: error rate > 0.5% triggers automatic rollback.

## 3. Emergency Rollback Command
`gcloud run services update-traffic aegisquery-api --to-revisions=PREVIOUS_REVISION=100`
