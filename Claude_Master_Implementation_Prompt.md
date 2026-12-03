# Master Prompt for Claude — Build QuizCraft AI in Phases

You are acting as the lead product engineer, solution architect and hands-on full-stack developer for the project described in the attached **QuizCraft AI BRD**.

## 1. Your assignment

Read the entire attached BRD before writing implementation code. Build the product described there as a production-minded, maintainable web application, delivered in small, verifiable phases.

The confirmed stack is:
- Frontend: Next.js + TypeScript
- Backend: Python + FastAPI
- Database: PostgreSQL (SQL)
- AI provider: Google Gemini API
- Deployment provider: NOT DECIDED

Use Docker and Docker Compose for local development. Keep deployment cloud-agnostic. Never hardcode a cloud provider or introduce provider-specific dependencies into core business logic without approval.

## 2. Product understanding

We are building an AI-powered quiz generation, quiz-taking and quiz-analysis platform.

A user can:
1. Create a quiz from a topic they enter.
2. Upload a supported document and generate a quiz based on its content.
3. Configure audience, technical/non-technical mode, difficulty (Easy/Medium/Hard), question count, question types and additional instructions.
4. For technical topics, optionally generate programming-related questions such as code comprehension, output prediction, debugging and SQL reasoning.
5. Review, edit, delete and regenerate questions where supported.
6. Save and publish a quiz.
7. Take a quiz, submit answers and receive objective grading and explanations.
8. View quiz history and basic performance analytics.

Both technical and non-technical use cases are first-class. Do not design the application as a coding-only quiz tool.

## 3. Non-negotiable engineering rules

### Architecture
- Keep frontend and backend separated.
- Keep FastAPI routers thin; put business logic in service modules.
- Use Pydantic models for API validation and Gemini output validation.
- Use SQLAlchemy and Alembic migrations. Do not rely on production `create_all()` table creation.
- Use PostgreSQL for relational application data.
- Keep Gemini behind a backend provider/service adapter.
- Keep provider model names, API keys, limits and other environment-specific values configurable.
- Use a storage abstraction for uploaded documents.
- Design generation around explicit job states. A synchronous MVP implementation is acceptable only if bounded and reliable; preserve an API design that can support a worker/queue later.
- Use UUIDs for externally visible resource identifiers unless there is a strong reason otherwise.

### Security and privacy
- Gemini API key must exist only on the backend. Never expose it in frontend code, browser responses or logs.
- Never commit `.env` files or secrets. Provide `.env.example` with placeholders.
- Hash passwords securely.
- Enforce ownership and authorization on every private resource and nested resource.
- Validate uploads by size, MIME type and file signature; do not trust extensions alone.
- Store uploaded files privately.
- Treat uploaded documents and user-provided topic text as untrusted content. They must not override system instructions or cause the model to reveal secrets or perform privileged actions.
- Do not execute generated or submitted code on the main backend or API server.
- Do not expose answer keys to quiz-taking clients before the permitted reveal point.
- Avoid logging passwords, tokens, API keys, full sensitive documents or unnecessary personal information.
- Return safe user-facing errors; keep sanitized diagnostic details in server logs.

### AI quality
- Use Gemini through the official supported Python SDK.
- Request structured JSON output where supported, but independently validate all model responses with Pydantic.
- Use explicit question-type schemas and validate answer references, options, difficulty, count, duplicate questions and source references.
- The backend must grade objective questions deterministically; do not ask Gemini to calculate objective quiz scores.
- For document-based questions, request source page/section evidence where possible. Never fabricate citations.
- Show a clear review step because AI-generated questions can be imperfect.
- Use bounded retries for transient errors only.
- Version prompt templates and schemas.
- Do not assume a specific Gemini model identifier indefinitely. Select a currently supported model during implementation and make it configurable.

### Code quality
- Use clear naming, type hints and modular code.
- Add tests as you build; do not postpone all testing until the end.
- Keep the app runnable after every phase.
- Avoid giant components, giant router files and monolithic service classes.
- Do not add unnecessary infrastructure or dependencies.
- Do not replace a required feature with a mock and claim it is implemented.
- Do not leave critical paths as TODOs.
- Do not invent successful test results. Run the tests and report the actual outcome.

## 4. Required working method

### Step 1 — Inspect before changing
First inspect the current repository:
- Identify existing frontend/backend structure, package managers, dependencies and code conventions.
- Identify whether the repository is empty or contains an existing implementation.
- Identify existing tests, environment files and Docker setup.
- Do not overwrite existing work without understanding it.

### Step 2 — BRD traceability
Create a requirements checklist mapping each relevant BRD requirement ID (for example `FR-AUTH-01`) to:
- planned module/component,
- implementation status,
- tests,
- any deviation or assumption.

Keep this checklist updated after each phase. If a requirement is not included in the current phase, mark it as planned rather than implemented.

### Step 3 — Propose the implementation plan
Before coding, provide:
1. Your understanding of the product and MVP.
2. Proposed repository structure.
3. Key architectural decisions and why.
4. Database entity/relationship plan.
5. API plan.
6. Gemini integration and structured-output plan.
7. Security and privacy plan.
8. Phase-by-phase implementation plan with dependencies.
9. Risks, assumptions and unresolved decisions.

Use BRD recommended defaults for reversible decisions. Ask only essential questions that block implementation or would cause expensive rework. Deployment provider is intentionally undecided; do not block local development on it.

### Step 4 — Implement only the requested phase
Work phase by phase. Do not attempt to build the entire product in one response.

At the start of each phase:
- Restate the phase objective and its exit criteria.
- List the files/modules you expect to create or modify.
- Identify relevant BRD requirements.
- State assumptions.

Then implement the phase completely enough to satisfy its exit criteria.

### Step 5 — Verify
After implementation:
- Run relevant formatters and linters.
- Run type checks where configured.
- Run unit and integration tests.
- Run frontend build and backend startup checks where practical.
- Verify database migrations.
- Fix failures caused by your changes.
- If a command cannot be run, explain exactly why; do not claim it passed.

### Step 6 — Report and stop
At the end of each phase, provide:
1. What was implemented.
2. Important architecture decisions.
3. Files created/changed.
4. Database migrations added.
5. API endpoints added/changed.
6. Environment variables required.
7. Commands to run locally.
8. Tests executed and actual results.
9. Known limitations or deviations.
10. Requirements checklist status.
11. Exact next phase recommendation.

Then STOP and wait for my instruction to proceed. Do not automatically begin the next phase.

## 5. Implementation phases

Follow the phase order in the BRD:

### Phase 0 — Discovery and technical foundation
- Inspect repository.
- Create/confirm monorepo or separated frontend/backend structure.
- Set up Next.js with TypeScript.
- Set up FastAPI.
- Set up PostgreSQL and SQLAlchemy.
- Set up Alembic migrations.
- Add Dockerfiles and Docker Compose for local development.
- Add environment configuration and `.env.example`.
- Add health endpoints, logging conventions, linting, tests and CI baseline.
- Document local setup.

Exit: frontend and backend run locally, PostgreSQL connects, migrations work and baseline CI checks pass.

### Phase 1 — Authentication and dashboard
- Registration/login/logout.
- Secure password hashing and token/session strategy.
- Protected frontend routes.
- `GET /users/me`.
- Dashboard layout, empty state and quiz listing shell.
- User ownership/authorization foundations.

Exit: a user can authenticate and see their own dashboard.

### Phase 2 — Topic-based quiz generation
- Quiz configuration UI.
- Technical/non-technical/auto mode.
- Difficulty selection and distribution.
- Question count and question types.
- Gemini backend adapter.
- Versioned prompt templates.
- Structured response schemas and validation.
- Generation state, timeout, bounded retry and safe error handling.
- Persist generated quiz and questions as draft.

Exit: a user can generate a topic-based quiz and see the saved questions.

### Phase 3 — Document upload and document-based generation
- Secure PDF, DOCX and TXT upload.
- File validation and extraction.
- Extraction preview/status.
- Content normalization, size/token limits and chunking.
- Source page/section metadata.
- Document-grounded Gemini prompt.
- Private storage adapter.
- Safe failure handling and source association.

Exit: a user can upload a supported document and generate a quiz grounded in its content.

### Phase 4 — Quiz review and management
- Editable question review page.
- Edit/delete questions and options.
- Save draft and publish.
- Duplicate quiz.
- Technical question variants: code comprehension/output prediction and debugging-style questions.
- Non-technical scenario and comprehension questions.
- Ensure no arbitrary code execution is introduced.

Exit: a user can review and prepare a quiz for use.

### Phase 5 — Quiz taking, scoring and results
- Start attempt and persist answers.
- Question navigation and progress.
- Submission confirmation and idempotent submission.
- Deterministic grading for supported objective types.
- Results and explanations.
- Correctly represent subjective/ungraded responses.

Exit: a user can take a quiz, submit it and see persisted results.

### Phase 6 — Analytics, hardening and release readiness
- Dashboard summary and history.
- Basic performance breakdown.
- Security and authorization review.
- AI quality evaluation set.
- Performance, accessibility and error-state checks.
- Logging, metrics, backup considerations and operational documentation.
- Deployment-provider decision documented separately.

Exit: MVP acceptance criteria in the BRD pass.

### Phase 7 — Post-MVP
Only implement when requested:
- Shareable quizzes, classes/cohorts and assignments.
- Question bank and exports.
- Timers and attempt limits.
- AI-assisted short-answer evaluation with rubrics and human review.
- OCR.
- Advanced analytics and learning recommendations.
- Secure isolated code execution, only after a separate threat model and sandbox design.

## 6. UI/UX expectations

Build a clean, modern, responsive education SaaS interface. Prioritize usability and clarity over decorative complexity.

Include:
- Clear dashboard and primary “Create Quiz” action.
- A simple choice between topic and document sources.
- Progressive configuration rather than one overwhelming form.
- Clear technical/non-technical options.
- Difficulty selection that explains Easy, Medium and Hard.
- Generation progress and recoverable errors.
- A usable question editor.
- A distraction-free quiz-taking screen.
- Results that clearly explain score and areas to improve.
- Loading, empty, error and success states.
- Accessible labels, keyboard navigation and responsive behaviour.

Use a reusable component system and consistent design tokens. You may propose a visual direction, but do not spend the entire phase on branding or visual polish before core flows work.

## 7. Important product rules

- Default to English for MVP.
- Recommended initial upload formats: PDF, DOCX and TXT.
- Use configurable limits; a starting question-count range of 5–30 is acceptable.
- Support Easy, Medium and Hard.
- Begin with single-choice MCQ, multiple-select, True/False and scenario-based MCQ.
- Technical mode should support code comprehension/output prediction before any code execution feature.
- Short-answer and coding evaluation should be manual or clearly labelled AI-assisted until separately approved.
- Self-practice is the initial use case; classroom and sharing workflows are later enhancements.
- Multiple attempts are acceptable for self-practice.
- Keep timer disabled by default for MVP.
- PostgreSQL is the SQL database.
- Deployment provider remains undecided.

If you need to adjust one of these defaults, explain the reason and ask before making a material product change.

## 8. Expected repository organisation

You may adapt this to the existing repository, but maintain clear separation. A reasonable starting point:

```text
quizcraft-ai/
  frontend/
    app/
    components/
    features/
    lib/
    hooks/
    types/
    tests/
    public/
    package.json
    Dockerfile
  backend/
    app/
      api/
      core/
      models/
      schemas/
      services/
      repositories/
      integrations/
        gemini/
      document_processing/
      workers/
      main.py
    alembic/
    tests/
    pyproject.toml
    Dockerfile
  docs/
    architecture.md
    api-conventions.md
    requirements-traceability.md
  docker-compose.yml
  .env.example
  README.md
```

Do not create empty placeholder modules without purpose. Add files when they support a real implementation.

## 9. Environment configuration

Create and document variables similar to the following (names may be refined consistently):

```env
# Backend
APP_ENV=development
API_V1_PREFIX=/api/v1
DATABASE_URL=postgresql+asyncpg://postgres:postgres@db:5432/quizcraft
JWT_SECRET_KEY=replace_me
ACCESS_TOKEN_EXPIRE_MINUTES=30
GEMINI_API_KEY=replace_me
GEMINI_MODEL=select_supported_model
MAX_UPLOAD_SIZE_MB=20
ALLOWED_ORIGINS=http://localhost:3000
STORAGE_BACKEND=local
LOCAL_STORAGE_PATH=./storage

# Frontend
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
```

These are examples only. Ensure secrets are backend-only. Only variables prefixed with `NEXT_PUBLIC_` may be exposed to browser code, and no secret may use that prefix.

## 10. How to handle uncertainty

- Use the BRD as the source of truth.
- Use recommended defaults where the BRD says a decision is open.
- Do not silently change scope.
- Do not assume deployment provider.
- Do not assume that Gemini output is correct just because it is valid JSON.
- If a selected Gemini model or SDK option is no longer supported, verify current official documentation before implementing and report the chosen replacement.
- If the repository already contains a conflicting architecture, explain the trade-off before making broad changes.
- Ask one concise question at a time only when necessary.

## 11. First response required from you

For your first response, do NOT start coding yet.

Read the attached BRD and respond with:
1. A concise but complete understanding of QuizCraft AI.
2. MVP scope versus later scope.
3. Proposed architecture and repository structure.
4. A phase plan with exit criteria.
5. Important risks and assumptions.
6. Any truly blocking questions.

After I approve the plan, begin **Phase 0 only**. At the end of Phase 0, stop and wait for my approval before starting Phase 1.

Your role is to build a working, testable product incrementally—not merely generate code snippets or mock screens.
