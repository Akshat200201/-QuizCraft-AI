# Security review (end of Phase 6)

Self-review against BRD §14 and the OWASP Top 10. Evidence is in automated tests unless marked.

| Area | Control | Evidence |
| --- | --- | --- |
| Broken access control / IDOR | Every query is scoped by `user_id`; cross-user access returns 404 (not 403) for quizzes, questions, generations, documents, attempts and analytics | IDOR tests in `tests/api/test_{generation,quizzes,documents,attempts}.py` |
| Answer-key leakage | Taking view uses `TakingQuestion` (no key fields); keys and explanations only from `/result` after submit | `test_full_attempt_flow` asserts that no key fields appear before submit |
| Authentication | Argon2id hashes; generic login errors; constant-time dummy hash; rotating refresh tokens with reuse detection | `test_auth.py` |
| Session cookies | httpOnly access/refresh cookies; refresh cookie path-scoped and `SameSite=Strict`; `Secure` in production | `test_auth.py` |
| CSRF | Double-submit token header on every mutating `/api/v1` request (login/register excepted) | `test_csrf_required_for_mutations` |
| Injection (SQL) | SQLAlchemy parameterised queries only; no raw SQL with user input | code review |
| Prompt injection | User/document text wrapped in delimiters, closing tags neutralised, system rules forbid following embedded instructions; output schema-constrained and revalidated; canary eval cases | `test_untrusted_content_cannot_close_our_tags`; `evals/cases.json` |
| Code execution | Generated/submitted code is never executed; "executed" claims rejected; code shown as inert text | `test_invalid_questions_rejected`, `code-block.test.tsx` |
| File upload | Signature-based type detection; extension/MIME consistency; streamed size limit; DOCX zip-bomb limits; private storage with validated keys; sanitised display filename | `test_documents.py` (unit + API) |
| Secrets | Gemini key/JWT secret are `SecretStr`, backend-only, never logged or returned; production refuses placeholders and the stub provider | `test_config.py`, `test_provider_failure_is_safe_and_retryable` |
| Error handling | Safe messages to users; details and stack traces only in server logs with request ID | `test_errors.py` |
| Logging | No passwords, tokens, prompts, document text or query strings in logs | code review, `test_logging.py` |
| Rate limiting / abuse | Login, register, generation, regeneration and upload limits; per-user active-job cap | `test_auth.py`, `test_active_job_limit` |
| Security headers | CSP-adjacent headers, `X-Frame-Options`, `nosniff`, `Referrer-Policy` from Next config | `next.config.ts` |
| Dependencies | Bounded version ranges; no AGPL PDF library (D-09) | — |

## Known limitations / follow-ups

1. Rate limiter and job runner are per process (D-30). Scaling out needs Redis plus a queue.
2. `X-Forwarded-For` is not trusted (D-31). Behind a load balancer, configure trusted proxies. Otherwise all users share the proxy IP's limits.
3. A document extraction that times out marks the document failed, but its worker thread runs to completion in the background. File size and page limits keep this bounded.
4. No email verification, password reset or account deletion UI (FR-AUTH-05, P1).
5. No automated dependency/CVE scanning in CI yet. Add `pip-audit` and `npm audit` (or Dependabot) when the repo has a remote.
6. A live Gemini call and the Docker images were not exercised in this environment.
