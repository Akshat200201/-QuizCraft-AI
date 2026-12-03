# Deployment decision record

**Status:** recommendation only. The provider stays **undecided** until the product owner
chooses (BRD §20). The codebase has no provider-specific code.

## What any target must provide

| Need | Why | Current implementation |
| --- | --- | --- |
| Two containers (frontend, backend) or equivalent processes | Same-origin proxy keeps cookies first-party | `frontend/Dockerfile` (standalone Next.js), `backend/Dockerfile` (uvicorn). **Not verified locally** (D-02) |
| Managed PostgreSQL 15+ with automated backups and PITR | Primary data store | Alembic migrations; run `alembic upgrade head` as a release step |
| Private object storage | Uploaded documents | `FileStorage` protocol; add an S3/GCS/Azure adapter (about 60 lines) |
| Secret manager | `JWT_SECRET_KEY`, `GEMINI_API_KEY`, DB URL | Settings read from the environment only |
| HTTPS + a reverse proxy/load balancer | Secure cookies, HSTS | `COOKIE_SECURE` forced on in production |
| Single backend instance **or** shared rate-limit/job infrastructure | Limiter and job runner are per process (D-30) | Scale out only after adding Redis + a queue |

## Options compared

| Option | Fit | Pros | Cons |
| --- | --- | --- | --- |
| **Google Cloud Run + Cloud SQL + Cloud Storage** | Strong | Same vendor and region as Gemini; scale-to-zero; Secret Manager; simple container deploys | Cold starts; min-instances=1 is needed for the in-process job runner |
| AWS App Runner/ECS + RDS + S3 | Strong | Mature; broad ecosystem | More setup (VPC, IAM); Gemini calls cross clouds |
| Azure Container Apps + Azure Database for PostgreSQL + Blob | Good | Good container platform | Same cross-cloud note |
| Render / Railway / Fly.io + managed Postgres | Good for an early MVP | Fastest to set up and cheap | Fewer compliance controls; object storage via a third party |

## Recommendation

**Google Cloud Run (2 services) + Cloud SQL for PostgreSQL + Cloud Storage + Secret Manager**.
Run the backend with `min-instances=1, max-instances=1` until the job runner and rate limiter
move to shared infrastructure. Reasons:

- lowest latency to the Gemini API;
- managed backups/PITR;
- container-native, which matches the existing Dockerfiles;
- no lock-in in application code.

### Release checklist (any provider)

1. Build both images in CI and push them to a registry.
2. Run `alembic upgrade head` against the target DB as a one-off job before shifting traffic.
3. Set the required environment:
   - `APP_ENV=production` and `AI_PROVIDER=gemini` (stub is refused in production);
   - a strong `JWT_SECRET_KEY` (production refuses placeholders);
   - `GEMINI_API_KEY` taken from the secret manager;
   - `ALLOWED_ORIGINS` and `METRICS_TOKEN`.
4. Point the frontend's `BACKEND_INTERNAL_URL` at the backend's internal URL. The backend need not be public.
5. Health checks: liveness `/health/live`, readiness `/health/ready` (backend) and `/api/health` (frontend).
6. Run a smoke test: register → generate a 5-question quiz → take → submit.
