# API Conventions

## Base paths

- Versioned API: `/api/v1` (configurable via `API_V1_PREFIX`).
- Infrastructure probes (unversioned): `/health/live`, `/health/ready`.
- OpenAPI: `/api/v1/openapi.json` and `/docs` — **disabled when `APP_ENV=production`**.
- Browsers call the Next.js origin (`/api/v1/...`), which proxies to the backend.

## Resources and IDs

- Plural nouns: `/quizzes`, `/quizzes/{quiz_id}/questions/{question_id}`.
- All externally visible IDs are UUIDs.
- Actions that are not CRUD use a verb sub-resource: `POST /quizzes/{id}/publish`.

## Status codes

| Code | Use |
| --- | --- |
| 200 / 201 | Success / created |
| 202 | Accepted async work (generation jobs) |
| 204 | Success with no body (delete) |
| 400 | Business-rule violation (`AppError`) |
| 401 / 403 | Unauthenticated / authenticated but not allowed |
| 404 | Not found **or not owned** (never reveal existence of other users' resources) |
| 409 | Conflict (duplicate, invalid state transition) |
| 413 / 415 | Upload too large / unsupported type |
| 422 | Request validation failed |
| 429 | Rate limited |
| 502 / 504 | Upstream (proxy / provider) unavailable / timed out |
| 503 | Not ready (dependency down) |

## Error format

Every error response:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The request is invalid.",
    "request_id": "8b1bff98e10a4f9b99e1ac2f97899a2b",
    "details": [{ "loc": ["body", "count"], "msg": "...", "type": "int_parsing" }]
  }
}
```

- `code` is stable and machine-readable; `message` is safe to show users.
- `details` is only populated for validation errors and never echoes submitted values.
- Unhandled errors return `internal_error` with a generic message; the stack trace is logged server-side with the same `request_id`.

## Correlation IDs

- Every response carries `X-Request-ID`. A caller-supplied `X-Request-ID` is reused only if it
  matches `^[A-Za-z0-9._-]{8,64}$`; otherwise a new one is generated.
- All log lines for the request include the same ID.

## Pagination

`?page=1&page_size=20`; `page_size` max 100. Response:
`{"items": [...], "page": 1, "page_size": 20, "total": 57}`.

## Idempotency

`POST /quiz-generations` accepts an `Idempotency-Key` header. A repeated key from the same user
returns the original job (200) instead of creating duplicate work. `POST /attempts/{id}/submit` is
idempotent by state: submitting an already-submitted attempt returns the stored result.

## Security rules

- Every private resource query is scoped by the authenticated user; cross-user access → 404.
- Quiz-taking responses use dedicated schemas that cannot contain answer keys before submission.
- Never return or log secrets, tokens, passwords, answer keys (pre-reveal) or raw document text.
- Logs record request path only, never query strings or bodies.

## Endpoint index (v1)

| Area | Endpoints |
| --- | --- |
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /users/me` |
| Generation | `POST /quiz-generations/detect-mode`, `POST /quiz-generations` (202, `Idempotency-Key`), `GET /quiz-generations/{id}`, `POST /quiz-generations/{id}/retry` |
| Quizzes | `GET/POST /quizzes`, `GET/PATCH/DELETE /quizzes/{id}`, `POST /quizzes/{id}/publish`, `/unpublish`, `/duplicate`, `GET /quizzes/{id}/analytics` |
| Questions | `POST /quizzes/{id}/questions`, `PATCH/DELETE /quizzes/{id}/questions/{qid}`, `POST .../{qid}/regenerate` |
| Documents | `POST /documents` (multipart, 202), `GET /documents`, `GET /documents/{id}`, `GET /documents/{id}/preview`, `DELETE /documents/{id}` |
| Attempts | `POST /quizzes/{id}/attempts` (201 new / 200 resumed), `GET /attempts`, `GET /attempts/{id}`, `PUT /attempts/{id}/answers/{qid}`, `POST /attempts/{id}/submit`, `GET /attempts/{id}/result` |
| Dashboard | `GET /dashboard/summary` |
| Ops (unversioned) | `GET /health/live`, `GET /health/ready`, `GET /metrics` |
