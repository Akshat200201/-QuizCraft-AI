# Decision Log

Per product-owner instruction, open decisions use the **recommended option** and are recorded
here without blocking on approval. Each entry can be revisited.

| # | Date | Decision | Rationale / alternatives |
| --- | --- | --- | --- |
| D-01 | 2026-12-03 | Monorepo with `frontend/` and `backend/` at the repository root | Clear separation; single CI; matches the master prompt layout |
| D-02 | 2026-12-03 | **No Docker for local development for now**; Postgres, backend and frontend run from the terminal. Dockerfiles + compose kept as unverified BRD deliverables | Product-owner instruction. Docker artifacts still support future portability (BRD §20) |
| D-03 | 2026-12-03 | Local PostgreSQL 17.12 from official EDB portable binaries in git-ignored `.local/`, managed by `scripts/db.ps1`, bound to 127.0.0.1 | No admin rights / Windows service; fully removable. Alternatives: winget system install, external server |
| D-04 | 2026-12-03 | Async SQLAlchemy 2.1 + asyncpg; Alembic with async `env.py`; empty baseline revision `0001_baseline` | BRD §9.2. Tables arrive with the phase that needs them; never `create_all()` |
| D-05 | 2026-12-03 | Health probes at `/health/live` and `/health/ready` (unversioned) | Infrastructure endpoints should not change with API versions |
| D-06 | 2026-12-03 | Same-origin **runtime proxy route handler** in Next.js (`/api/v1/*` → backend) instead of `next.config` rewrites | `next.config` is serialized at build time, so rewrites would bake the backend URL into the image. Proxy keeps cookies first-party and avoids CORS |
| D-07 | 2026-12-03 | Auth (Phase 1): short-lived JWT access token + rotating refresh token, both in httpOnly SameSite=Lax cookies; refresh tokens stored hashed; Argon2id password hashing; CSRF header check on mutating requests | No tokens in JS-readable storage; real logout/revocation |
| D-08 | 2026-12-03 | Gemini via official `google-genai` SDK; model chosen from current Google docs in Phase 2 and set via `GEMINI_MODEL` | `google-generativeai` is deprecated; model IDs change over time |
| D-09 | 2026-12-03 | PDF extraction with **pypdf** (BSD) rather than PyMuPDF | PyMuPDF is AGPL — licensing risk for a SaaS |
| D-10 | 2026-12-03 | Answer keys stored only in `questions.answer_key_json` referencing option UUIDs (no `is_correct` column) | Single source of truth; separate taker schemas prevent leakage |
| D-11 | 2026-12-03 | Generation jobs API is async (202 + polling); MVP runner in-process, bounded | BRD §10; swap for a queue later without API change |
| D-12 | 2026-12-03 | Short-answer / programming-problem questions are stored and shown with model answer/rubric but **excluded from the score** ("Not auto-graded") | BRD §6.6 & §23: manual review in MVP; self-practice user is their own reviewer |
| D-13 | 2026-12-03 | Node: support **20.19+** locally; CI and Docker use **Node 24 LTS**. Test tooling pinned to Node-20-compatible versions (Vitest 4, jsdom 27) | Local machine has Node 20.19 (EOL). Upgrade to Node 24 recommended; then Vitest 5 can be adopted |
| D-14 | 2026-12-03 | Backend packaging: `pyproject.toml` with bounded version ranges, installed with pip (no uv) | uv not installed locally; pip works everywhere. A lock file (e.g. `uv lock`/pip-tools) is a later hardening item |
| D-15 | 2026-12-03 | CI on **GitHub Actions** | Most common; easily ported. Unrelated to the (undecided) deployment provider |
| D-16 | 2026-12-03 | Local URLs use `127.0.0.1` rather than `localhost` | On this Windows machine `localhost` resolves to IPv6 first, adding ~2 s per new DB connection |
| D-17 | 2026-12-03 | Logs: JSON lines when `LOG_JSON=true` (deployed), readable text with key=value extras locally; access log records path only | BRD §19; query strings/bodies may contain sensitive data |
| D-18 | 2026-12-03 | Frontend keeps Next.js 16 defaults `cacheComponents` + `partialPrefetching`; `output: "standalone"` | Current framework defaults; standalone output is host-agnostic |
| D-19 | 2026-12-03 | shadcn/ui, React Hook Form + Zod, TanStack Query added in Phase 1 when first needed; Playwright E2E added when the first user journey exists | Avoid unused dependencies in Phase 0 |
| D-20 | 2026-12-03 | BRD and master prompt stay at the repo root (not moved) | Avoid moving user-supplied files |
| D-21 | 2026-12-03 | Gemini model **`gemini-3.8-flash`** (stable) as default; `gemini-3.5-flash-lite` documented as the cheaper option. Configurable via `GEMINI_MODEL` | Verified against Google's current model list; `gemini-2.5-*` is deprecated. Flash balances quality/latency/cost for structured JSON |
| D-22 | 2026-12-03 | Flat JSON response schema (`quiz-output-v1`) with empty strings for not-applicable fields, plus server-side Pydantic revalidation through the same `QuestionInput` used for manual edits | Flat schemas are the most reliably honoured by structured output; one validator for AI and human edits |
| D-23 | 2026-12-03 | Stub AI provider (`AI_PROVIDER=stub`) for local dev, tests and E2E; outputs are labelled "[Stub]"; **refused in production** | Deterministic, no key/network; never presented as real AI output |
| D-24 | 2026-12-03 | Multiple-select grading is **all-or-nothing** | Deterministic and unambiguous; partial credit is a later setting |
| D-25 | 2026-12-03 | Deleting a quiz that has attempts **archives** it (results kept); otherwise hard delete | Preserves history (FR-ANALYTICS-02) |
| D-26 | 2026-12-03 | Questions are **snapshotted** into the attempt at start; grading/results use the snapshot | Later edits never change past results |
| D-27 | 2026-12-03 | Attempts: owner-only (sharing is out of MVP scope, BRD §5); answer keys/explanations revealed only after submission; in-progress attempt is resumed | BRD §10 reveal rule |
| D-28 | 2026-12-03 | UI built from small in-house Tailwind components instead of shadcn/ui | Few components needed; avoids generator churn; same accessibility patterns |
| D-29 | 2026-12-03 | Frontend API types hand-written in `lib/api/types.ts` (not generated from OpenAPI) | Small surface; one file to review; generation can be added later |
| D-30 | 2026-12-03 | In-memory, per-process rate limiter and in-process background runner | Fine for a single instance; multi-instance deployments need Redis/queue (see `docs/operations.md`) |
| D-31 | 2026-12-03 | Client IP for rate limiting uses the socket address; `X-Forwarded-For` is **not** trusted by default | Spoofable unless behind a known proxy; enable via proxy config at deployment |
| D-32 | 2026-12-03 | Document deletion removes the stored file and extracted sections; quizzes keep their questions and show the source as unavailable | Privacy + history |
| D-33 | 2026-12-03 | Metrics: dependency-free Prometheus text at `/metrics` (route-template labels, optional bearer token) | Low cardinality, no new dependency; `prometheus_client` later if multi-process |
| D-34 | 2026-12-03 | Accessibility verified by component patterns + role-based E2E locators; automated axe audit deferred | Time-boxed; recommended next step |
| D-35 | 2026-12-03 | Playwright E2E runs against real backend/DB with the stub provider on ports 8001/3100 | Exercises the full stack without external calls |
| D-36 | 2026-12-03 | Light / dark / system theme via a `.dark` class on `<html>` that re-maps the Tailwind palette variables in `globals.css` (plus `bg-surface`/`bg-background` tokens), instead of per-component `dark:` classes. Choice stored in `localStorage` (`qc-theme`), applied by an inline head script before paint; read with `useSyncExternalStore` | One place to theme every screen; no flash of the wrong theme; follows OS changes and syncs across tabs. Charts and code blocks use their own fixed/validated colours |
| D-37 | 2026-12-03 | The DB session dependency is `scope="function"`, so the transaction commits **before** the response is sent | With FastAPI's default request scope the commit ran after responding: clients could see "200 published" then read the old draft, or get a 200 for a change whose commit failed. Regression test: `test_changes_are_committed_before_the_response` |
| D-38 | 2026-12-03 | UI feedback: toasts for action results (errors on validation/upload stay inline), skeleton loaders for lists, keyboard shortcuts on the take-quiz screen (←/→, 1–9/A–I, T/F); animations disabled under `prefers-reduced-motion` | More responsive feel without hiding errors next to the fields they belong to |
| D-39 | 2026-12-03 | `cn()` only joins classes (no tailwind-merge); responsive show/hide goes on wrapper elements, not on component `className` | Avoids a dependency; a conflicting `hidden` would otherwise lose to a component's own `inline-flex` |

## Deployment provider

Still **undecided** (BRD §20). Nothing provider-specific is in the codebase. Options, trade-offs
and a recommendation are in [deployment.md](deployment.md).
