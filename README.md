# QuizCraft AI

AI-powered quiz generation, quiz-taking and performance analysis for technical and
non-technical subjects. Product requirements: [QuizCraft_AI_BRD_v1.md](QuizCraft_AI_BRD_v1.md).

| Layer    | Stack                                                                    |
| -------- | ------------------------------------------------------------------------ |
| Frontend | Next.js 16 (App Router) + TypeScript + Tailwind CSS 4                    |
| Backend  | Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2 (async) + Alembic     |
| Database | PostgreSQL 17                                                            |
| AI       | Google Gemini (`gemini-3.8-flash`) via the official `google-genai` SDK, backend only |
| Deploy   | **Undecided** — kept provider-agnostic (see [docs/decisions.md](docs/decisions.md)) |

Current status: **MVP Phases 0–6 implemented.** Users can:

- register and sign in;
- generate quizzes from a topic or an uploaded PDF/DOCX/TXT;
- review and edit the questions;
- publish, take and get deterministic grading;
- view results, history and the dashboard.
- switch between light, dark and system themes on every screen (toggle in the header, auth
  pages and landing page; also under Profile → Appearance);
- answer quizzes from the keyboard (←/→ to move, 1–9 or A–I to choose, T/F for true/false).

See [docs/requirements-traceability.md](docs/requirements-traceability.md).

## Repository layout

```text
backend/    FastAPI app (app/), Alembic migrations (alembic/), tests (tests/)
frontend/   Next.js app (app/, components/, lib/), tests (tests/)
scripts/    Local developer helpers (db.ps1 — local PostgreSQL)
backend/evals/        AI evaluation set (run with python -m scripts.run_ai_eval)
frontend/e2e/         Playwright end-to-end tests
docs/       Architecture, API conventions, decisions, BRD traceability
.github/    CI workflow
```

## Prerequisites

- Python **3.12**
- Node.js **20.19+** (Node 24 LTS recommended — Node 20 is end-of-life; CI uses 24)
- Windows PowerShell (commands below), or adapt paths for macOS/Linux

## Local development (no Docker)

All services run directly from the terminal. Use **three terminals**.

### 1. PostgreSQL (project-local, portable)

PostgreSQL runs from portable binaries in `.local/pgsql` (git-ignored), listening on
`127.0.0.1:5432` only. No admin rights or Windows service required.

First-time setup (downloads ~370 MB):

```powershell
New-Item -ItemType Directory -Force .local | Out-Null
Invoke-WebRequest https://get.enterprisedb.com/postgresql/postgresql-17.12-1-windows-x64-binaries.zip -OutFile .local\pg.zip
Expand-Archive .local\pg.zip -DestinationPath .local; Remove-Item .local\pg.zip
powershell -ExecutionPolicy Bypass -File .\scripts\db.ps1 init     # creates role + quizcraft, quizcraft_test DBs and starts the server
```

Day to day:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\db.ps1 start    # or: stop | status | psql
```

Dev-only credentials: user `quizcraft` / password `quizcraft`. To remove everything,
stop the server and delete `.local/`.

### 2. Backend (http://127.0.0.1:8000)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
Copy-Item .env.example .env     # then set JWT_SECRET_KEY and GEMINI_API_KEY (see comments)
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- Liveness: http://127.0.0.1:8000/health/live · Readiness (checks DB): http://127.0.0.1:8000/health/ready
- OpenAPI docs (non-production only): http://127.0.0.1:8000/docs

**AI provider.** `AI_PROVIDER=gemini` needs a real `GEMINI_API_KEY`. With no key, set
`AI_PROVIDER=stub` to get clearly labelled placeholder questions, so you can try the whole app
offline. The stub is refused when `APP_ENV=production`.

> Use `127.0.0.1` rather than `localhost` in URLs: on Windows `localhost` may try IPv6 first,
> adding ~2 s to every new DB connection.

### 3. Frontend (http://localhost:3000)

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

The browser only talks to the Next.js origin; `/api/v1/*` is proxied server-side to
`BACKEND_INTERNAL_URL`, so no API URL or secret is shipped to the browser.

## Quality checks

```powershell
# Backend (from backend/)
.\.venv\Scripts\ruff check . ; .\.venv\Scripts\ruff format --check .
.\.venv\Scripts\mypy app tests scripts alembic/env.py
$env:TEST_DATABASE_URL = "postgresql+asyncpg://quizcraft:quizcraft@127.0.0.1:5432/quizcraft_test"
.\.venv\Scripts\pytest            # DB tests are skipped if TEST_DATABASE_URL is unset

# Frontend (from frontend/)
npm run lint ; npm run format:check ; npm run typecheck ; npm run test ; npm run build

# End-to-end (from frontend/, after `npm run build`, DB running and migrated; first time: npx playwright install chromium)
npm run e2e        # starts its own backend (stub AI, port 8001) and frontend (port 3100)

# AI evaluation set (from backend/). Uses the configured provider; Gemini costs tokens
.\.venv\Scripts\python -m scripts.run_ai_eval --provider stub
```

> Run frontend tests from **PowerShell/cmd**, not Git Bash: Git Bash reports the drive letter in
> lower case (`d:`), which makes Vitest load itself twice and fail with
> "failed to find the current suite".

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs the same checks plus migrations
(upgrade → downgrade → upgrade) against a PostgreSQL service, and fails if any `.env` file is committed.

## Configuration

| File                    | Purpose                                                    |
| ----------------------- | ---------------------------------------------------------- |
| `backend/.env.example`  | Backend settings for terminal runs (copy to `backend/.env`) |
| `frontend/.env.example` | Frontend server-side settings (copy to `.env.local`)       |
| `.env.example`          | Settings for the optional Docker Compose stack             |

Secrets (`JWT_SECRET_KEY`, `GEMINI_API_KEY`) exist **only** in the backend environment. Never
commit `.env` files; never use a `NEXT_PUBLIC_` prefix for a secret. In `APP_ENV=production`
the backend refuses to start with a placeholder or short JWT secret.

## Docker (optional, not currently used)

`docker-compose.yml` and the Dockerfiles are provided for future portability (BRD §20) but are
**not verified** yet — the current workflow is terminal-only.

## Documentation

- [docs/architecture.md](docs/architecture.md) — components, layering, request flow
- [docs/api-conventions.md](docs/api-conventions.md) — URL, error, pagination and security conventions
- [docs/decisions.md](docs/decisions.md) — decision log (recommended defaults adopted)
- [docs/requirements-traceability.md](docs/requirements-traceability.md) — BRD requirement status
- [docs/operations.md](docs/operations.md) — runbook: logs, metrics, backups, incidents
- [docs/security-review.md](docs/security-review.md) — security controls and known limitations
- [docs/deployment.md](docs/deployment.md) — deployment options and recommendation (undecided)
