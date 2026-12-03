# Requirements Traceability

Status values: **Implemented** (code + automated tests), **Partial** (works with a stated gap),
**Deferred** (P1/P2, post-MVP), **Not verified** (exists but was not run in this environment).

_Last updated: end of Phase 6 (2026-12-03)._

Test locations: backend `backend/tests/{unit,api,integration}`, frontend `frontend/tests`,
end-to-end `frontend/e2e`. Test names below are files unless noted.

## Foundation / non-functional

| Ref | Requirement | Module | Status | Tests / evidence | Notes |
| --- | --- | --- | --- | --- | --- |
| BRD §9.1 | Next.js + TypeScript + Tailwind | `frontend/` | Implemented | `npm run build`, `typecheck` | Next 16.5, React 19.3, Tailwind 4 |
| BRD §9.2 | FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, asyncpg | `backend/` | Implemented | full pytest suite | |
| BRD §9.5 | PostgreSQL; migrations only | `alembic/versions/0001–0004` | Implemented | `integration/test_database.py` round trip; `alembic check` clean | |
| BRD §9.6 | Ruff, mypy (strict), ESLint, Prettier, pytest, Vitest, Playwright, CI | configs, `.github/workflows/ci.yml` | Implemented locally; CI **Not verified** | all pass locally | No GitHub remote yet (D-15) |
| BRD §12 | Consistent error format + correlation ID | `core/errors.py`, `core/middleware.py` | Implemented | `unit/test_errors.py`, `unit/test_app.py` | |
| BRD §12 | Pagination, idempotency | `schemas/common.py`, generation API | Implemented | `api/test_quizzes.py`, `api/test_generation.py::test_idempotency_key_returns_same_job` | Attempt submit is idempotent by state |
| BRD §14 | Secrets backend-only, `.env` never committed | config, `.gitignore`, CI secrets-guard | Implemented | `unit/test_config.py` | |
| BRD §14 | Rate limiting (auth, generation, upload) | `core/rate_limit.py` | Implemented (per process) | `api/test_auth.py` | In-memory; see D-30 |
| BRD §14 | CSRF protection for cookie auth | `api/deps.py::csrf_protect` | Implemented | `api/test_auth.py`, `api/test_quizzes.py::test_csrf_required_for_mutations` | |
| BRD §15 | Accessibility (labels, keyboard, focus, non-colour status, table alternatives) | UI components | Implemented (manual review) | `components/*.test.tsx`, E2E uses role/label locators | No automated axe audit (D-34) |
| BRD §19 | Health, structured logs, request IDs, metrics | `api/health.py`, `core/logging.py`, `api/metrics.py` | Implemented | `unit/test_app.py`, `unit/test_logging.py`, `unit/test_metrics.py` | |
| BRD §20 | Dockerfiles + Compose | `*/Dockerfile`, `docker-compose.yml` | **Not verified** | not run | Docker intentionally unused (D-02) |
| BRD §20 | Storage adapter (local + object-storage boundary) | `app/storage/` | Implemented (local) | `api/test_documents.py` | Object-storage adapter when provider chosen |
| BRD §20 | Deployment provider | `docs/deployment.md` | Recommendation documented; **undecided** | — | Cloud-agnostic code |

## Authentication & profile

| ID | Pri | Module | Status | Tests |
| --- | --- | --- | --- | --- |
| FR-AUTH-01 | P0 | `services/auth.py`, `api/v1/auth.py`, `features/auth` | Implemented | `api/test_auth.py`, E2E register |
| FR-AUTH-02 | P0 | logout revokes refresh family, clears cookies | Implemented | `api/test_auth.py` |
| FR-AUTH-03 | P0 | Argon2id (`core/security.py`) | Implemented | `api/test_auth.py` |
| FR-AUTH-04 | P0 | owner-scoped queries in every service; 404 on cross-user | Implemented | IDOR tests in `test_generation.py`, `test_quizzes.py`, `test_documents.py`, `test_attempts.py` |
| FR-AUTH-05 | P1 | — | Deferred | — |
| FR-AUTH-06 | P1 | display name stored/shown; preferences not editable | Partial | profile page |

## Dashboard

| ID | Pri | Module | Status | Tests |
| --- | --- | --- | --- | --- |
| FR-DASH-01 | P0 | dashboard + header "Create quiz" | Implemented | E2E |
| FR-DASH-02 | P0 | `GET /dashboard/summary` recent quizzes | Implemented | `test_attempts.py::test_dashboard_and_quiz_analytics` |
| FR-DASH-03 | P0 | stat tiles + score trend (Recharts, table view) | Implemented | same + E2E |
| FR-DASH-04 | P0 | app-shell navigation | Implemented | E2E |
| FR-DASH-05 | P1 | quiz search + status filter (sort: newest first) | Partial (early) | `test_quizzes.py::test_update_list_search_duplicate_delete` |

## Quiz creation & configuration

| ID | Pri | Module | Status | Tests |
| --- | --- | --- | --- | --- |
| FR-CREATE-01 | P0 | wizard step 1 | Implemented | E2E (topic + document) |
| FR-CREATE-02 | P0 | title/topic/description/subject/audience | Implemented | `wizard-state.test.ts` |
| FR-CREATE-03, 06 | P0 | difficulty mix (presets + percentages = 100), largest-remainder allocation | Implemented | `unit/test_domain.py`, `wizard-state.test.ts`, E2E |
| FR-CREATE-04 | P0 | count 5–30 (`QUIZ_MIN/MAX_QUESTIONS`) | Implemented | `test_generation.py::test_incompatible_settings_rejected` |
| FR-CREATE-05 | P0 | single/multiple/true-false/scenario MCQ/short answer | Implemented | `test_generation.py::test_topic_generation_end_to_end` |
| FR-CREATE-07 | P0 | technical / non-technical / auto + "Suggest a mode" | Implemented | `unit/test_domain.py::test_detect_mode`, `test_generation.py::test_auto_mode_detection` |
| FR-CREATE-08 | P0 | instructions (treated as untrusted) | Implemented | `test_generation_validation.py::test_untrusted_content_cannot_close_our_tags` |
| FR-CREATE-09 | P0 | client + server validation of incompatible settings | Implemented | `test_generation.py::test_request_validation`, `wizard-state.test.ts` |
| FR-CREATE-10 | P1 | presets | Deferred | — |

## Document upload & processing

| ID | Pri | Module | Status | Tests |
| --- | --- | --- | --- | --- |
| FR-DOC-01 | P0 | PDF, DOCX, TXT/MD only | Implemented | `unit/test_documents.py::test_detect_*` |
| FR-DOC-02 | P0 | size (streamed), pages, extracted chars limits | Implemented | `test_documents.py::test_upload_size_limit`, `test_extract_txt_and_limits` |
| FR-DOC-03 | P0 | signature-based detection + extension/MIME consistency; DOCX zip-bomb guards | Implemented | `test_detect_rejects`, `test_docx_zip_checks` |
| FR-DOC-04 | P0 | empty/corrupt/encrypted/scanned rejected with actionable messages | Implemented | `test_extract_pdf_failures`, `test_scanned_pdf_fails_with_reason` |
| FR-DOC-05 | P0 | per-page (PDF), heading (DOCX/MD) sections | Implemented | `test_extract_pdf_pages`, `test_extract_docx_headings_and_tables` |
| FR-DOC-06 | P0 | processing/ready/failed + reason; UI polling | Implemented | `api/test_documents.py`, E2E |
| FR-DOC-07 | P0 | owner + quiz `source_document_id` | Implemented | `test_document_generation_with_verified_references` |
| FR-DOC-08 | P0 | budgeted, relevance-ranked section selection | Implemented | `test_select_sections_budget_and_relevance` |
| FR-DOC-09 | P0 | delimiter neutralisation + system rules; canary eval cases | Implemented | prompt test, `evals/cases.json` injection cases |
| FR-DOC-10 | P1 | OCR | Deferred | scanned PDFs rejected with explanation |
| FR-DOC-11 | P1 | delete = soft-delete + text + file removal; quizzes keep questions | Implemented (early) | `test_document_generation_with_verified_references` |

## AI quiz generation

| ID | Pri | Module | Status | Tests |
| --- | --- | --- | --- | --- |
| FR-AI-01 | P0 | `integrations/gemini` backend-only, `SecretStr` | Implemented | `test_config.py`, `test_missing_api_key_fails_job_safely` |
| FR-AI-02 | P0 | `generation/prompts.py` (`quiz-gen-v1`) | Implemented | prompt test |
| FR-AI-03 | P0 | `response_json_schema` (`quiz-output-v1`) | Implemented | `test_pipeline.py::test_success_first_call` |
| FR-AI-04 | P0 | Pydantic envelope + `QuestionInput` revalidation | Implemented | `test_generation_validation.py` |
| FR-AI-05 | P0 | malformed/missing/duplicate/unsupported/rate-limit/timeout handling | Implemented | `test_pipeline.py`, `test_generation_validation.py` |
| FR-AI-06 | P0 | bounded retries with jitter, transient errors only | Implemented | `test_transient_errors_are_retried_with_bound`, `test_non_transient_error_not_retried` |
| FR-AI-07 | P0 | plan per slot + one top-up round + warning if short | Implemented | `test_top_up_round_fills_missing_questions`, `test_fewer_questions_produces_warning` |
| FR-AI-08 | P0 | answer + explanation required | Implemented | `test_invalid_questions_rejected` |
| FR-AI-09, 10 | P0 | excerpt verified against source text, else "unavailable" | Implemented | `test_verified_reference_requires_real_excerpt`, `SourceRef` UI test |
| FR-AI-11 | P0 | drafts reviewed before publish | Implemented | E2E |
| FR-AI-12 | P0 | job stores provider, model, prompt/schema version, tokens, latency, status | Implemented | `test_topic_generation_end_to_end` |
| FR-AI-13 | P1 | single-question regenerate | Implemented (early) | `test_regenerate_question_with_stub` |
| FR-AI-14 | P1 | second-pass quality check | Deferred | deterministic validators only |
| FR-AI-15 | P1 | AI review warning | Implemented (early) | quiz editor, wizard |
| Live Gemini call | — | `GeminiProvider` | **Not verified** | — | No API key in this environment; mapping unit-tested |

## Question types (BRD §6.6)

| Type | Status | Notes |
| --- | --- | --- |
| Single choice, multiple select, true/false, scenario MCQ | Implemented | Multiple select is all-or-nothing (D-24) |
| Code output / comprehension / debugging / SQL reasoning | Implemented | Snippet required; read-only `CodeBlock`; no execution; "I ran this" claims rejected |
| Short answer, programming problem | Implemented | Model answer + rubric; **not auto-graded** (D-12) |

## Review & management

| ID | Pri | Status | Tests |
| --- | --- | --- | --- |
| FR-REVIEW-01 … 03 | P0 | Implemented | `test_manual_quiz_question_crud_and_publish`, E2E edit |
| FR-REVIEW-04 | P0 | Implemented (quizzes are drafts until published) | same |
| FR-REVIEW-05 | P0 | Implemented (publish revalidates every question) | same |
| FR-REVIEW-06 | P0 | Implemented | `test_update_list_search_duplicate_delete` |
| FR-REVIEW-07 | P1 | Implemented (early) | regenerate test |
| FR-REVIEW-08 | P1 | Deferred | — |

## Quiz taking

| ID | Pri | Status | Tests |
| --- | --- | --- | --- |
| FR-TAKE-01 … 06 | P0 | Implemented (one question at a time, progress, change/clear answers, confirm submit) | `test_full_attempt_flow`, E2E |
| FR-TAKE-07 | P0 | Implemented (answers saved per question; snapshot at start) | `test_full_attempt_flow` |
| FR-TAKE-08 | P1 | Partial: autosave + resume implemented; timer/attempt limits deferred | same |
| FR-TAKE-09 | P1 | Deferred | — |

## Evaluation & results

| ID | Pri | Status | Tests |
| --- | --- | --- | --- |
| FR-RESULT-01, 02 | P0 | Implemented (`domain/grading.py`) | `unit/test_grading.py` |
| FR-RESULT-03 | P0 | Implemented (revealed after submission) | `test_full_attempt_flow` (keys absent before submit) |
| FR-RESULT-04 | P0 | Implemented (by difficulty and type) | same |
| FR-RESULT-05 | P0 | Implemented | same, E2E |
| FR-RESULT-06 | P0 | Implemented (`needs_review`, excluded from score) | `test_attempt_totals_exclude_short_answer` |
| FR-RESULT-07, 08 | P1 | Deferred | — |

## History & analytics

| ID | Pri | Status | Tests |
| --- | --- | --- | --- |
| FR-ANALYTICS-01 | P0 | Implemented | `test_quizzes.py` |
| FR-ANALYTICS-02 | P0 | Implemented (history page) | `test_full_attempt_flow`, E2E |
| FR-ANALYTICS-03 | P0 | Implemented (quiz results page, trend, per-question correct rate) | `test_dashboard_and_quiz_analytics` |
| FR-ANALYTICS-04 | P1 | Partial (difficulty performance shown) | same |
| FR-ANALYTICS-05 | P1 | Deferred | — |

## MVP acceptance criteria (BRD §18)

| # | Criterion | Status | Evidence |
| --- | --- | --- | --- |
| 1 | Register, log in, see own dashboard | Met | auth tests, E2E |
| 2 | Topic quiz generation | Met with stub provider; live Gemini **not verified** | `test_topic_generation_end_to_end`, E2E |
| 3 | Document quiz generation | Met with stub provider | `test_document_generation_with_verified_references`, E2E |
| 4 | Reject invalid files safely | Met | document tests, E2E |
| 5 | Technical code questions without execution | Met | validation + `CodeBlock` tests |
| 6 | Non-technical conceptual + scenario questions | Met (stub); quality depends on live model (eval set) | eval harness |
| 7 | AI output schema-validated before persistence | Met | validation/pipeline tests |
| 8 | Review/edit/delete/save questions | Met | quiz tests, E2E |
| 9 | Publish/start quiz and submit | Met | attempt tests, E2E |
| 10 | Deterministic backend grading | Met | `test_grading.py` |
| 11 | Results/history persisted and visible to owner | Met | attempt + analytics tests |
| 12 | No cross-user access by changing IDs | Met | IDOR tests per resource |
| 13 | Gemini key absent from frontend / responses | Met by design | backend-only config, server-only proxy, error-sanitisation test |
| 14 | Automated tests for critical flows | Met | 151 backend, 33 frontend unit, 3 E2E |
| 15 | Local env startable via documented commands (+ Compose) | Partial | terminal workflow verified; Compose not verified (D-02) |
