# Operations runbook

## Processes

| Process | Command (local) | Health |
| --- | --- | --- |
| PostgreSQL | `pwsh scripts/db.ps1 start` (portable, 127.0.0.1:5432) | `pwsh scripts/db.ps1 status` |
| Backend | `cd backend; .venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000` | `GET /health/live`, `GET /health/ready` |
| Frontend | `cd frontend; npm run dev` (or `npm run build; npm start`) | `GET /api/health` |

Background work (quiz generation, document extraction) runs **inside the backend process**,
bounded by `GENERATION_MAX_CONCURRENCY`. On startup, any job or document left `queued` or
`processing` is marked `failed` with code `interrupted`:

- the user can retry a generation;
- an interrupted document must be uploaded again.

Run **one** backend instance until a shared queue and rate-limit store exist (D-30).

## Configuration

All settings are environment variables (see `backend/.env.example`, `frontend/.env.example`).

- **Secrets:** `JWT_SECRET_KEY`, `GEMINI_API_KEY` and `DATABASE_URL` must come from a secret manager in deployed environments.
- **Rotating the JWT secret:** invalidates all access tokens. Users get a new access token via refresh. Refresh tokens are opaque DB rows, so they stay valid.
- **Rotating the Gemini key:** update the secret and restart the backend.

## Logs

- One JSON line per event when `LOG_JSON=true`. Each line carries a `request_id`, which is also returned in the `X-Request-ID` header and error bodies.
- Access logs record the path and status only, never query strings or bodies.
- Generation logs record job ID, latency, token counts and error codes, never prompts or document text.
- To investigate a user-reported error, search the logs for the `request_id` shown in the UI error.

## Metrics (`GET /metrics`, Prometheus text)

| Metric | Meaning |
| --- | --- |
| `http_requests_total{method,route,status}` | request counts by route template and status class |
| `http_request_duration_seconds_sum/_count{method,route}` | average latency per route |
| `generation_jobs_total{outcome,code}` | completed/failed generations, by error code |
| `llm_tokens_total{direction}` | input/output tokens (cost tracking) |
| `document_processing_total{outcome,code}` | extraction outcomes |

Set `METRICS_TOKEN` and scrape with `Authorization: Bearer <token>`, or keep `/metrics` on a
private network. Counters are per process and reset on restart.

Suggested alerts:

- 5xx rate above 2% for 5 minutes;
- `generation_jobs_total{outcome="failed"}` above 20% of jobs over 15 minutes;
- `provider_rate_limited` or `provider_auth_failed` codes appearing;
- `/health/ready` failing.

## Backups and restore

Deployed environments rely on managed Postgres automated backups with point-in-time recovery
(see `docs/deployment.md`). Back up uploaded files with the object-storage provider's
versioning or replication.

Manual logical backup and restore (local or ad hoc):

```powershell
# Backup (custom format, compressed)
.local\pgsql\bin\pg_dump.exe -h 127.0.0.1 -U quizcraft -d quizcraft -Fc -f quizcraft-YYYYMMDD.dump
# Restore into an empty database
.local\pgsql\bin\pg_restore.exe -h 127.0.0.1 -U quizcraft -d quizcraft_restore --no-owner quizcraft-YYYYMMDD.dump
```

Restore drill:

1. Restore into a scratch database.
2. Run `alembic current` and confirm it reports head.
3. Point a backend at it and check `/health/ready`.
4. Sign in and open a quiz.

Local uploaded files live in `backend/storage/`. Back them up together with the DB dump, because
document rows reference files by storage key.

## Data retention and deletion

- **Deleting a document** removes the file and extracted text immediately. The metadata row is soft-deleted.
- **Deleting a quiz** hard-deletes it when it has no attempts. A quiz with attempts is archived so results are kept.
- **Account deletion** is not exposed in the MVP. Do it manually with `DELETE FROM users WHERE id = ...`. Cascades remove the user's quizzes, attempts and documents, but delete their storage files first.

## AI quality and cost checks

- `python -m scripts.run_ai_eval` runs the fixed evaluation set (`backend/evals/cases.json`) against the configured provider. It reports:
  - delivery rate;
  - difficulty and type adherence;
  - explanations;
  - verified-reference rate;
  - prompt-injection canary leaks.
- Run it after any prompt, schema or model change. The Gemini run costs tokens.
- `--provider stub` checks the harness offline; CI runs it this way.

## Common incidents

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Generations fail with `provider_not_configured` | Missing or placeholder `GEMINI_API_KEY` | Set the key and restart |
| `provider_rate_limited` spikes | Gemini quota | Lower `GENERATION_MAX_CONCURRENCY` or request more quota; users can retry |
| Jobs stuck in `processing` | Backend crashed mid-job | Restart; jobs are marked `interrupted` and become retryable |
| `/health/ready` 503 | DB unreachable | Check DB status and `DATABASE_URL`; app recovers automatically |
| Documents fail `no_extractable_text` | Scanned PDF | Expected (OCR deferred); user uploads a text-based file |
