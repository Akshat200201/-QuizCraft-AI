# Architecture

## Overview

```text
Browser
  │  same origin (cookies first-party, no CORS needed)
  ▼
Next.js (frontend/)
  ├─ pages / components (App Router, Cache Components enabled)
  └─ /api/v1/* route handler ── server-side proxy (runtime-configured BACKEND_INTERNAL_URL)
                                   │
                                   ▼
FastAPI (backend/)
  ├─ middleware: request ID + access log, CORS
  ├─ api/            thin routers (HTTP only)
  ├─ services/       business rules (auth, quizzes, questions, generation,
  │                  documents, attempts, analytics)
  ├─ domain/         pure logic: planning, mode detection, grading, text
  ├─ generation/     prompt, output schema, validation, grounding, pipeline
  ├─ integrations/   LLM provider protocol, Gemini adapter, stub provider
  ├─ documents/      upload signature checks + text extraction
  ├─ storage/        private file storage adapter (local)
  └─ workers/        bounded in-process background runner
        │
        ├── PostgreSQL 17 (application data, Alembic migrations)
        ├── Private file storage (local adapter → object storage later)
        └── Gemini API (server-to-server only)
```

## Backend layering

| Layer | Location | Responsibility |
| --- | --- | --- |
| Config | `app/core/config.py` | All env-specific values via Pydantic Settings; secrets as `SecretStr`; production guard rails |
| Logging | `app/core/logging.py` | JSON (deployed) or text (local) logs with `service`, `request_id` and structured extras |
| Errors | `app/core/errors.py` | `AppError` hierarchy → consistent error body; generic 500s; validation errors never echo input |
| Middleware | `app/core/middleware.py` | Pure-ASGI request ID (accepts safe incoming IDs only) + access log (path only, no query strings) |
| DB | `app/db/` | Async engine/session factory, naming conventions, UUID + timestamp mixins |
| API | `app/api/` | Health probes at `/health/*`; versioned routes under `/api/v1` |
| Models | `app/models/` | ORM models; imported in `app/models/__init__.py` so Alembic sees them |

App is built by `create_app(settings)` (factory) so tests can inject settings. The engine is
created in the lifespan and disposed on shutdown (graceful SIGTERM handling via uvicorn).

## Frontend structure

| Path | Responsibility |
| --- | --- |
| `app/api/v1/[...path]/route.ts` | Same-origin proxy to FastAPI (header allow-list, path-traversal guard, timeout → 504, safe 502) |
| `app/api/health/route.ts` | Frontend liveness |
| `lib/server/*` | Server-only modules (`import "server-only"` prevents accidental client bundling) |
| `components/` | Reusable UI components |
| `tests/` | Vitest + Testing Library unit tests |

## Health and readiness

- `GET /health/live` — process up; no dependency checks.
- `GET /health/ready` — DB `SELECT 1` with a 3 s bound; returns 503 `{"status":"unavailable"}` without leaking connection details.

## Generation jobs

`POST /api/v1/quiz-generations` → 202 + job ID; client polls `GET .../{job_id}`. States:
`queued → processing → completed | failed`. MVP runner is in-process (semaphore-bounded,
timeout, bounded retries for transient errors only); stale `processing` jobs are failed on
startup. The API contract allows a queue/worker to replace the runner without client changes.

## Data model

UUID primary keys, `created_at`/`updated_at`, explicit FKs, indexes and cascade rules. Tables
per BRD §11 (`users`, `refresh_tokens`, `documents`, `document_sections`, `quizzes`,
`questions`, `question_options`, `generation_jobs`, `quiz_attempts`, `attempt_answers`). Answer keys live only in
`questions.answer_key_json` (referencing option UUIDs); quiz-taking schemas cannot include them.

## Generation pipeline

1. `GenerationService.create` validates the configuration:
   - question count range;
   - mode resolution (auto → heuristic detection);
   - incompatible focus areas;
   - document ownership and readiness;
   - per-user active-job cap.
2. It then stores a `queued` job and schedules it.
3. `execute_generation_job` builds a slot plan. Difficulty uses largest-remainder allocation and question types are interleaved. For document sources it selects relevant sections within a character budget.
4. `run_pipeline` calls the provider with the versioned system instruction (`quiz-gen-v1`) and JSON schema (`quiz-output-v1`):
   - transient errors and malformed JSON are retried a bounded number of times;
   - every question is converted and revalidated through `QuestionInput`;
   - duplicates and execution claims are rejected;
   - citations are verified against the source text, otherwise marked unavailable;
   - one top-up round fills missing slots.
5. Accepted questions become a **draft** quiz. The job records provider, model, versions, tokens, latency and warnings.

## Attempts and grading

- **Start:** a published quiz is snapshotted into `quiz_attempts.questions_snapshot_json`.
- **Answers:** stored per question and validated against the snapshot.
- **Submit:** takes a row lock, grades deterministically (`domain/grading.py`) and stores the totals. A repeated submit returns the stored result.
- **Short answers:** marked `pending_review` and excluded from the score.
- **Results:** answer keys and explanations are returned only from `/attempts/{id}/result`, after submission.
