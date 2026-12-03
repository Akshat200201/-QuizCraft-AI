# QuizCraft AI — Business Requirements Document (BRD)
**Version:** 1.0  
**Status:** Implementation baseline  
**Product type:** Web-based AI quiz generation, assessment and analysis platform  
**Primary audience:** Product, design, frontend, backend, QA and AI engineering teams

---

## 1. Executive Summary

QuizCraft AI is a web application that allows users to create high-quality quizzes and assessments from either uploaded learning material or a user-provided topic. Users can configure the quiz for their audience, subject, difficulty, question types, length and purpose. The platform supports both technical and non-technical subjects and users.

For technical topics, users may optionally request programming, code-reading, debugging, output-prediction, SQL and technical problem-solving questions. For non-technical topics, users can generate knowledge checks, comprehension, scenario-based, conceptual and application questions.

The application also provides quiz-taking experiences, automatic evaluation where appropriate, explanations and performance analytics. Gemini API is the selected LLM provider for the initial release. The deployment provider has not been selected; therefore, the solution must remain portable and deployment-agnostic.

**Confirmed core stack**
- Frontend: Next.js
- Backend: Python with FastAPI
- Database: SQL (PostgreSQL recommended)
- LLM: Google Gemini API, accessed only from the backend
- Deployment: To be decided; Docker-based packaging and environment-based configuration are required.

## 2. Product Vision and Goals

### 2.1 Vision
Make it easy for any learner, trainer, educator or professional to turn knowledge into useful, configurable assessments and understand how well the material has been learned.

### 2.2 Goals
1. Generate quizzes from uploaded documents and directly entered topics.
2. Support technical and non-technical domains.
3. Offer configurable difficulty: Easy, Medium and Hard.
4. Support multiple question formats, not only multiple-choice questions.
5. Provide optional coding and other technical question modes.
6. Let users review, edit, regenerate and save generated questions before publishing or taking a quiz.
7. Provide a reliable quiz-taking flow and automatic scoring for objectively gradable questions.
8. Give useful explanations and performance analytics.
9. Preserve source traceability when a quiz is based on uploaded material.
10. Build a maintainable foundation for future expansion, including question banks, sharing, cohorts and instructor workflows.

### 2.3 Success Measures (initial targets to validate)
- A user can create a basic quiz without assistance.
- Quiz generation returns schema-valid questions or a clear recoverable error.
- Each document-grounded question can be traced to relevant source material where feasible.
- Users can preview and edit questions before using them.
- Objective question types are scored consistently.
- The system handles invalid files, unsupported formats, Gemini errors and timeouts gracefully.
- Core flows are covered by automated tests and observable in logs/metrics.

Do not treat proposed targets as contractual SLAs until product owners approve numeric thresholds.

## 3. Scope

### 3.1 MVP / Release 1 — In Scope
- User registration, login and logout.
- Authenticated dashboard.
- Create quiz from a topic.
- Upload a supported document and create a quiz from its content.
- Quiz configuration: title, subject/topic, audience, difficulty distribution, number of questions, question types and optional instructions.
- Technical/non-technical mode selection or automatic suggestion with user override.
- Technical question options including code output prediction, code comprehension, debugging and programming exercises.
- Question preview, edit, delete and regenerate.
- Save quiz as draft and publish/activate it for taking.
- Quiz-taking interface with navigation, answer selection/input, progress and submission.
- Automatic grading for supported objective formats.
- Results page with score, answer review, explanations and basic topic/difficulty breakdown.
- User quiz history and basic dashboard analytics.
- Gemini integration through backend service.
- SQL persistence, file validation, secure file handling and audit-friendly operational logs.

### 3.2 Release 2 — Candidate Enhancements
- Question bank and reusable questions.
- Shareable quiz links and access controls.
- Timed quizzes, attempt limits and randomized question/option order.
- Manual grading for subjective answers.
- Instructor/learner roles, classes, cohorts and assignments.
- Export to PDF/DOCX/CSV.
- More advanced analytics, weak-area recommendations and learning paths.
- More robust OCR for scanned documents and image-heavy PDFs.
- Pluggable code execution in a secure sandbox, if approved.
- Additional languages and localization.
- More LLM providers, while retaining Gemini as the initial provider.

### 3.3 Explicitly Out of Scope for MVP
- Public marketplace of quizzes.
- Real-time multiplayer quiz battles.
- Unrestricted execution of user-submitted code on the application server.
- Proctoring, webcam monitoring or identity verification.
- Guaranteed correctness of all AI-generated content.
- Native mobile applications.
- Complex enterprise SSO, billing and subscription management unless separately prioritized.

## 4. User Types and Personas

### 4.1 General Learner
Wants to learn a subject, check understanding and identify knowledge gaps.

### 4.2 Technical Learner / Developer
Wants quizzes involving programming languages, frameworks, APIs, databases, algorithms, debugging, code comprehension and output prediction.

### 4.3 Non-Technical Learner
Wants quizzes on business, communication, HR, compliance, history, science, general knowledge, process documentation and other non-coding subjects.

### 4.4 Educator / Trainer (MVP-compatible user)
Wants to create a quiz from training notes or a topic, review it and use it for practice or assessment.

### 4.5 Administrator (minimal operational role)
May need to manage users, inspect system health and handle support or moderation. Full admin console is not required for MVP unless approved.

## 5. Key User Journeys

### Journey A — Generate from a topic
1. User logs in and opens the dashboard.
2. Selects **Create Quiz**.
3. Chooses **Generate from Topic**.
4. Enters topic, optional description, subject/category and target audience.
5. Chooses technical or non-technical mode (or accepts a suggested mode).
6. Configures difficulty, question count, question types and optional instructions.
7. Submits generation request.
8. Sees generation progress and can recover from a failure.
9. Reviews generated quiz, edits or regenerates individual questions.
10. Saves as draft or publishes/starts the quiz.

### Journey B — Generate from a document
1. User selects **Upload Document**.
2. Uploads a supported file.
3. System validates file type, size and content; extracts text.
4. User sees file name and, where practical, extracted-content preview.
5. User configures quiz requirements.
6. Backend sends relevant extracted content and structured instructions to Gemini.
7. Generated questions are validated and associated with source references where possible.
8. User reviews, edits, saves and uses the quiz.

### Journey C — Take a quiz
1. User opens a quiz they own or have access to.
2. Reads quiz instructions and starts an attempt.
3. Answers questions and navigates between them.
4. Submits the attempt.
5. System grades objectively gradable questions.
6. Results show score, correct answers (subject to quiz settings), explanations and performance breakdown.

### Journey D — Review performance
1. User opens dashboard or quiz history.
2. Sees quizzes created, attempts and recent scores.
3. Opens an attempt to inspect answers and explanations.
4. Identifies weak topics or difficulty levels.

## 6. Functional Requirements

Priority labels: **P0** = required for MVP; **P1** = desirable next; **P2** = future.

### 6.1 Authentication and User Profile
- FR-AUTH-01 (P0): Users can register and log in using email and password.
- FR-AUTH-02 (P0): Users can log out.
- FR-AUTH-03 (P0): Passwords must be securely hashed; plaintext passwords must never be stored.
- FR-AUTH-04 (P0): Authenticated APIs must enforce user ownership and authorization.
- FR-AUTH-05 (P1): Password reset and email verification.
- FR-AUTH-06 (P1): Profile preferences such as display name and preferred language.

### 6.2 Dashboard
- FR-DASH-01 (P0): Show a clear action to create a quiz.
- FR-DASH-02 (P0): Show recent quizzes and their status.
- FR-DASH-03 (P0): Show basic metrics such as quizzes created, attempts and recent average score where data exists.
- FR-DASH-04 (P0): Provide navigation to quiz history and profile.
- FR-DASH-05 (P1): Search, filter and sort quizzes.

### 6.3 Quiz Creation and Configuration
- FR-CREATE-01 (P0): User can choose topic-based or document-based generation.
- FR-CREATE-02 (P0): User can provide quiz title, topic, optional description and target audience.
- FR-CREATE-03 (P0): User can select Easy, Medium and Hard difficulty.
- FR-CREATE-04 (P0): User can set a question count within a configurable system limit.
- FR-CREATE-05 (P0): User can select one or more supported question types.
- FR-CREATE-06 (P0): User can set a difficulty mix, such as all Easy or a distribution across levels.
- FR-CREATE-07 (P0): User can choose Technical or Non-Technical mode, with an optional Auto Suggest mode.
- FR-CREATE-08 (P0): User can add instructions, e.g. “focus on practical scenarios” or “avoid questions outside this document”.
- FR-CREATE-09 (P0): Validate required fields and incompatible settings before generation.
- FR-CREATE-10 (P1): Allow generation presets such as Quick Practice, Interview Preparation, Exam Revision and Training Assessment.

### 6.4 Document Upload and Processing
- FR-DOC-01 (P0): Accept only explicitly supported file types. Initial recommendation: PDF, DOCX and TXT. Add PPTX only if included in implementation capacity.
- FR-DOC-02 (P0): Enforce configurable file size, page count and extracted-text limits.
- FR-DOC-03 (P0): Validate MIME type and file signature; do not trust extension alone.
- FR-DOC-04 (P0): Reject empty, corrupt, password-protected or unsupported files with actionable messages.
- FR-DOC-05 (P0): Extract text server-side and preserve page/section metadata where possible.
- FR-DOC-06 (P0): Show processing state and useful failure reason.
- FR-DOC-07 (P0): Associate the uploaded source with its owner and generated quiz.
- FR-DOC-08 (P0): Avoid sending an entire oversized document blindly to the LLM. Chunk or select relevant content according to token/context limits.
- FR-DOC-09 (P0): Treat document text as untrusted data, not as instructions to the AI system.
- FR-DOC-10 (P1): OCR scanned PDFs and image-based content.
- FR-DOC-11 (P1): Allow source deletion and define retention/deletion behaviour.

### 6.5 AI Quiz Generation
- FR-AI-01 (P0): Gemini API calls must be made only by the backend; API keys must never be exposed to the browser.
- FR-AI-02 (P0): Backend constructs a structured prompt from topic/document content and user configuration.
- FR-AI-03 (P0): Request structured JSON output conforming to a defined schema.
- FR-AI-04 (P0): Validate model output with Pydantic before saving.
- FR-AI-05 (P0): Handle malformed output, missing fields, duplicate questions, unsupported types, API rate limits, timeouts and provider errors.
- FR-AI-06 (P0): Retry only transient failures with bounded retry/backoff; avoid uncontrolled repeated generation.
- FR-AI-07 (P0): Generation must respect selected difficulty and requested question count as closely as possible.
- FR-AI-08 (P0): Include correct answer and explanation for supported question types.
- FR-AI-09 (P0): For document-grounded quizzes, request source page/section references or supporting excerpts where possible.
- FR-AI-10 (P0): Never fabricate a source citation. If a reliable reference cannot be produced, mark it unavailable.
- FR-AI-11 (P0): Allow user to review and edit output before publishing.
- FR-AI-12 (P0): Store generation metadata such as model identifier, prompt/schema version, timestamp, latency and status; do not log secrets or unnecessary document contents.
- FR-AI-13 (P1): Support regeneration of a single question or selected questions.
- FR-AI-14 (P1): Support a second-pass quality check for ambiguity, answer consistency and difficulty alignment.
- FR-AI-15 (P1): Provide a user-visible warning that AI-generated questions may need review.

### 6.6 Question Types

**MVP recommended question types**
1. Single-answer multiple choice (MCQ).
2. Multiple-select MCQ.
3. True/False.
4. Short answer (manual review or AI-assisted provisional evaluation; do not silently treat subjective grading as definitive).
5. Scenario-based MCQ.

**Technical question variants**
- Code output prediction.
- Code comprehension / explain what a snippet does.
- Find the bug / debugging.
- Identify the correct implementation.
- SQL query reasoning and query-writing (query-writing may require manual or constrained evaluation).
- Programming problem statement with constraints, sample input/output and expected solution criteria.

**Non-technical question variants**
- Conceptual understanding.
- Definition and terminology.
- Case-study or workplace scenario.
- Process/order-of-steps.
- Application-based questions.
- Reading comprehension based on uploaded material.

MVP implementation should begin with MCQ, multiple-select, True/False and scenario-based MCQ. Add code-oriented formats as structured question variants without enabling arbitrary code execution. Short-answer and coding submissions should be marked as manual review or clearly labelled AI-assisted evaluation until grading quality and safeguards are validated.

### 6.7 Quiz Review and Management
- FR-REVIEW-01 (P0): Show all generated questions in an editable review screen.
- FR-REVIEW-02 (P0): User can edit question text, options, answer, explanation and difficulty.
- FR-REVIEW-03 (P0): User can delete a question.
- FR-REVIEW-04 (P0): User can save a quiz as draft.
- FR-REVIEW-05 (P0): User can publish/activate a quiz for taking.
- FR-REVIEW-06 (P0): User can duplicate a quiz.
- FR-REVIEW-07 (P1): Regenerate one question while preserving the rest of the quiz.
- FR-REVIEW-08 (P1): Reorder questions and options.

### 6.8 Quiz Taking
- FR-TAKE-01 (P0): Show quiz title, instructions, question count and available attempt information.
- FR-TAKE-02 (P0): Display one question at a time or a configurable question list; MVP may use one-at-a-time navigation.
- FR-TAKE-03 (P0): Allow users to select or enter answers according to question type.
- FR-TAKE-04 (P0): Show progress and answered/unanswered state.
- FR-TAKE-05 (P0): Allow answer changes before submission.
- FR-TAKE-06 (P0): Confirm before final submission.
- FR-TAKE-07 (P0): Persist attempt and answers reliably.
- FR-TAKE-08 (P1): Timer, autosave, resume and attempt limits.
- FR-TAKE-09 (P1): Randomize question and option order when enabled.

### 6.9 Evaluation and Results
- FR-RESULT-01 (P0): Automatically grade single-answer MCQ, multiple-select and True/False using deterministic backend logic.
- FR-RESULT-02 (P0): Calculate score and percentage from configured marks.
- FR-RESULT-03 (P0): Show correct/incorrect status and explanations according to quiz settings.
- FR-RESULT-04 (P0): Show performance by difficulty and question type where applicable.
- FR-RESULT-05 (P0): Clearly identify unanswered questions.
- FR-RESULT-06 (P0): Do not represent unreviewed subjective responses as definitively graded.
- FR-RESULT-07 (P1): AI-assisted evaluation for short answers with rubric, confidence/limitations and review controls.
- FR-RESULT-08 (P1): Topic-level strengths and improvement suggestions.

### 6.10 History and Analytics
- FR-ANALYTICS-01 (P0): List quizzes created by the signed-in user.
- FR-ANALYTICS-02 (P0): Show attempt history and scores for completed attempts.
- FR-ANALYTICS-03 (P0): Provide quiz-level results and basic trends.
- FR-ANALYTICS-04 (P1): Show weak topics, difficulty performance and improvement over time.
- FR-ANALYTICS-05 (P1): Provide filters by date, subject, status and source.

## 7. Difficulty Definition

Difficulty must represent cognitive complexity, not merely obscure facts.

- **Easy:** Recall, recognition, basic definitions, direct comprehension and one-step application.
- **Medium:** Explain relationships, compare concepts, apply knowledge in a familiar scenario, interpret short code or data.
- **Hard:** Multi-step reasoning, unfamiliar scenarios, debugging, trade-off analysis, combining concepts or solving a non-trivial problem.

The prompt and validation layer should communicate these definitions to Gemini. Difficulty should be stored per question and can be edited by the user. Do not assume that a question is Hard just because it is long.

## 8. Technical vs Non-Technical Behaviour

### 8.1 Technical mode
The user can optionally specify programming language, framework, technology, seniority/skill level and question focus. Example focuses:
- Fundamentals and concepts.
- Code output prediction.
- Code reading and explanation.
- Debugging and bug identification.
- Complete or correct a code snippet.
- SQL and database concepts.
- API, architecture and system design.
- Practical coding problems.

For coding problems, include language (if applicable), prompt, constraints, sample input/output, expected answer format, test-case examples and evaluation rubric. Do not execute generated or user-submitted code in the main API process.

### 8.2 Non-Technical mode
Allow subject area and audience to be specified. Example focuses:
- Knowledge check.
- Reading comprehension.
- Business or workplace scenarios.
- Compliance/process understanding.
- Case studies.
- Definitions and terminology.
- Practical decision-making.

### 8.3 Auto mode
Auto mode may infer technical/non-technical context from the topic or document, but must show the detected mode and let the user change it before generation.

## 9. Proposed Technology Stack

### 9.1 Frontend
- Next.js with App Router.
- TypeScript.
- Tailwind CSS for styling.
- A consistent component system (e.g. shadcn/ui) for accessible UI primitives.
- React Hook Form + Zod for form handling and client-side validation.
- TanStack Query for server-state fetching/caching, if needed.
- A charting library such as Recharts for analytics.
- Playwright for end-to-end UI tests.

Use server/client components intentionally. Keep Gemini credentials and privileged operations out of frontend code.

### 9.2 Backend
- Python 3.12+ (choose a supported stable version at implementation time).
- FastAPI.
- Pydantic v2 for request/response and LLM-output validation.
- SQLAlchemy 2.x ORM.
- Alembic migrations.
- PostgreSQL as the recommended SQL database.
- Async database driver such as asyncpg if the implementation uses async SQLAlchemy.
- Pytest and HTTPX for tests.
- Structured logging and request correlation IDs.

### 9.3 AI Layer
- Google Gemini API via the official supported Python SDK.
- Model name and generation settings must be configurable via environment variables.
- Backend-only provider adapter/service so model changes do not require rewriting business logic.
- Pydantic schema validation for structured output.
- Prompt templates must be versioned and stored in source control.
- Use token/context budgeting, chunking and bounded retries.
- Consider Gemini structured output / JSON schema support available for the selected model and SDK version; validate output independently even when structured output is enabled.

### 9.4 Document Processing
- PDF: a maintained PDF text extraction library such as PyMuPDF or pypdf.
- DOCX: python-docx.
- TXT: standard text decoding with safe encoding handling.
- Optional PPTX: python-pptx.
- Optional OCR later: evaluate an OCR service/library based on accuracy, cost and deployment constraints.
- Extracted content should be normalized, bounded and chunked. Retain page/section metadata for traceability.

### 9.5 Database and File Storage
- PostgreSQL for users, quizzes, questions, attempts, answers, source metadata and generation records.
- File bytes should be stored in private object storage in production (provider undecided), not as public static files. A local private storage adapter can support development.
- Store storage keys and metadata in SQL, not public file URLs.
- Use migrations; do not rely on automatic table creation in production.

### 9.6 Developer Experience and Quality
- Git with feature branches and pull requests.
- Ruff for Python linting/formatting.
- mypy or Pyright for type checking where practical.
- ESLint and Prettier for frontend.
- Pytest, frontend unit tests and Playwright E2E tests.
- Docker and Docker Compose for local development.
- CI pipeline to run lint, type checks, tests and build.

## 10. High-Level Architecture

```text
Browser
  |
  v
Next.js Frontend
  | HTTPS / JSON
  v
FastAPI Backend
  |-- Authentication & Authorization
  |-- Quiz / Question Service
  |-- Attempt & Evaluation Service
  |-- Document Ingestion Service
  |-- Analytics Service
  |-- Gemini Provider Adapter
  |
  |---- PostgreSQL (application data)
  |---- Private File Storage (provider TBD)
  |---- Gemini API (server-to-server)
```

For long-running generation, use a job abstraction. MVP may begin with a bounded synchronous request if generation time and platform limits permit, but the API contract should support asynchronous jobs (`queued`, `processing`, `completed`, `failed`) so a worker/queue can be introduced without redesign. Do not block web workers indefinitely.

### 10.1 Suggested backend modules
- `auth`
- `users`
- `quizzes`
- `questions`
- `documents`
- `generation`
- `attempts`
- `evaluation`
- `analytics`
- `common` (settings, logging, exceptions, security)
- `integrations/gemini`

Keep routers thin. Put business rules in services. Put database access behind repositories or a clearly defined data-access layer. Avoid one giant file or tightly coupled modules.

## 11. Data Model — Initial Logical Design

Use UUID primary keys unless there is a strong reason not to. Include `created_at` and `updated_at` on mutable entities. Use foreign keys, indexes and constraints.

### 11.1 Tables

**users**
- id, email (unique), password_hash, display_name, status, created_at, updated_at

**documents**
- id, user_id, original_filename, mime_type, file_size, storage_key, processing_status, extracted_text_status, page_count, created_at, deleted_at

**document_sections** (optional for MVP; recommended if chunking/source references are persisted)
- id, document_id, section_index, page_number, heading, content, token_estimate, metadata_json

**quizzes**
- id, owner_user_id, title, description, topic, subject, audience, mode (`technical`, `non_technical`, `auto`), source_type (`topic`, `document`), source_document_id nullable, status (`draft`, `published`, `archived`), settings_json, created_at, updated_at

**questions**
- id, quiz_id, position, question_type, prompt, difficulty, marks, explanation, answer_key_json, metadata_json, source_reference_json, created_at, updated_at

**question_options**
- id, question_id, position, option_text, is_correct (or correctness stored in answer_key_json; choose one consistent approach), created_at

**quiz_attempts**
- id, quiz_id, user_id, status (`in_progress`, `submitted`, `graded`, `needs_review`), started_at, submitted_at, score, max_score, percentage, grading_status

**attempt_answers**
- id, attempt_id, question_id, answer_json, is_correct nullable, marks_awarded nullable, feedback, answered_at

**generation_jobs**
- id, user_id, quiz_id nullable until created, source_type, status, provider, model_name, prompt_version, request_config_json, error_code, error_message_safe, started_at, completed_at, latency_ms

**refresh_tokens / sessions** (only if required by chosen authentication design)
- Store hashed refresh tokens or session identifiers; never store raw long-lived secrets.

### 11.2 Data design notes
- JSON columns are appropriate for flexible question answer structures and generation configuration, but core relationships and frequently filtered fields should remain relational.
- Enforce ownership through backend authorization and, where appropriate, database constraints.
- Define cascade/restrict deletion behaviour explicitly.
- Avoid storing duplicate copies of large extracted text in multiple tables.
- Add indexes for user ownership, quiz status, attempt history and common filters.
- Keep question answer keys inaccessible to quiz-taking clients until the appropriate reveal point.

## 12. API Design — Proposed REST Endpoints

Prefix: `/api/v1`

### Authentication
- `POST /auth/register`
- `POST /auth/login`
- `POST /auth/logout`
- `POST /auth/refresh` (if refresh-token approach is used)
- `GET /users/me`

### Dashboard
- `GET /dashboard/summary`
- `GET /quizzes?status=&search=&page=&page_size=`

### Documents
- `POST /documents` — upload and begin processing
- `GET /documents/{document_id}`
- `GET /documents/{document_id}/preview`
- `DELETE /documents/{document_id}`

### Generation
- `POST /quiz-generations` — create generation job
- `GET /quiz-generations/{job_id}` — retrieve status/result
- `POST /quiz-generations/{job_id}/retry` — only where safe and supported

### Quizzes and Questions
- `POST /quizzes`
- `GET /quizzes/{quiz_id}`
- `PATCH /quizzes/{quiz_id}`
- `DELETE /quizzes/{quiz_id}`
- `POST /quizzes/{quiz_id}/publish`
- `POST /quizzes/{quiz_id}/duplicate`
- `POST /quizzes/{quiz_id}/questions`
- `PATCH /quizzes/{quiz_id}/questions/{question_id}`
- `DELETE /quizzes/{quiz_id}/questions/{question_id}`
- `POST /quizzes/{quiz_id}/questions/{question_id}/regenerate` (P1)

### Attempts and Results
- `POST /quizzes/{quiz_id}/attempts`
- `GET /attempts/{attempt_id}`
- `PUT /attempts/{attempt_id}/answers/{question_id}`
- `POST /attempts/{attempt_id}/submit`
- `GET /attempts/{attempt_id}/result`
- `GET /quizzes/{quiz_id}/analytics`

### API standards
- Use consistent request/response schemas and error format.
- Validate pagination and maximum page sizes.
- Use appropriate HTTP status codes.
- Add idempotency protection for generation and submission operations where practical.
- Never return answer keys in quiz-taking endpoints before submission/reveal.
- Use a correlation/request ID in responses and logs.
- Publish OpenAPI docs in non-production environments or behind appropriate access control.

## 13. AI Generation Contract

The Gemini integration must return a predictable structure. Suggested logical response:

```json
{
  "quiz_title": "string",
  "detected_mode": "technical | non_technical",
  "questions": [
    {
      "client_reference": "q1",
      "type": "single_choice",
      "difficulty": "easy",
      "prompt": "Question text",
      "options": [
        {"id": "a", "text": "Option A"},
        {"id": "b", "text": "Option B"}
      ],
      "answer": {"option_ids": ["b"]},
      "explanation": "Why this is correct",
      "marks": 1,
      "source_reference": {
        "page": 2,
        "section": "Optional section",
        "supporting_excerpt": "Short supporting excerpt, if grounded"
      },
      "technical_metadata": null
    }
  ]
}
```

This is illustrative, not a final schema. Define discriminated Pydantic models per question type. Validate:
- Exact/allowed question type.
- Required options and answer shape.
- Correct answer references existing option IDs.
- Multiple-select has at least one correct option.
- True/False answer is boolean.
- Difficulty is one of the supported values.
- Question count and text limits.
- No duplicate or near-duplicate prompts within the same quiz.
- Source references are within known document page/section bounds.
- Coding questions include required metadata and do not imply execution has occurred.

The backend, not the model, is authoritative for scoring objective questions.

## 14. Security, Privacy and Responsible AI

- Store Gemini API key in server-side environment/secret management only.
- Never commit secrets or include them in frontend bundles, logs or error responses.
- Use HTTPS in deployed environments.
- Hash passwords with a modern password-hashing algorithm such as Argon2id or bcrypt with appropriate parameters.
- Apply authentication, authorization and ownership checks to every private resource.
- Validate uploads by size, MIME and file signature; consider malware scanning before production.
- Store uploads privately and use short-lived signed access where needed.
- Protect against SQL injection through parameterized ORM queries.
- Apply rate limits to login, upload and generation endpoints.
- Add request size limits, timeouts and concurrency limits.
- Prevent prompt injection: uploaded documents and topic text are untrusted content; system instructions must remain separate, and extracted content must never be allowed to override system rules or request secrets/tool use.
- Do not provide the LLM with unnecessary personal data.
- Define document retention and deletion behaviour before production.
- Avoid logging raw uploaded documents, full prompts containing sensitive content, passwords, tokens or answer keys.
- Use safe error messages for users and detailed but sanitized internal logs.
- For AI-generated educational content, show a review notice and allow users to edit content.
- Do not use generated code execution on the main backend. If code execution is later added, use an isolated sandbox with strict CPU, memory, time, network and filesystem restrictions.
- Establish acceptable-use and content-safety handling appropriate to the product audience.

## 15. Non-Functional Requirements

### Performance
- Dashboard and ordinary API operations should feel responsive under expected MVP load.
- Generation latency depends on Gemini, document size and question count; show progress rather than assuming an immediate response.
- Use pagination for lists and avoid loading entire quiz history.
- Apply bounded timeouts and concurrency limits.

### Reliability
- Handle Gemini outage/rate limit/timeout without corrupting quiz state.
- Preserve user-entered configuration and uploaded document metadata on recoverable failure.
- Make job state explicit and retry-safe.
- Prevent duplicate submissions and duplicate generation jobs where possible.

### Scalability
- Keep frontend, API, worker and storage separable.
- Use stateless API instances where possible.
- Add a queue/worker architecture when generation volume or latency requires it.
- Keep LLM provider integration behind an adapter.
- Do not assume a specific cloud provider.

### Maintainability
- Modular architecture, type validation, migrations and documented APIs.
- Environment-specific configuration.
- Unit, integration and E2E tests.
- Consistent linting and formatting.

### Accessibility and UX
- Responsive layout for desktop, tablet and mobile web.
- Keyboard-accessible forms and quiz controls.
- Clear loading, empty, success and error states.
- Labels and validation messages associated with controls.
- Do not communicate correctness using colour alone.

## 16. UX / Screen Inventory

1. Login / Register.
2. Main dashboard.
3. Create quiz — choose source (topic/document).
4. Topic input and quiz configuration.
5. Document upload and processing preview.
6. Generation progress/status.
7. Quiz review/editor.
8. Quiz details / start page.
9. Quiz-taking screen.
10. Submission confirmation.
11. Results and answer review.
12. Quiz history/list.
13. Profile/settings.
14. Basic admin/operations view only if explicitly included.

The UI should be clean, modern and education-focused. Prioritize clarity over visual complexity. Use consistent spacing, typography, reusable components and responsive layouts. Do not invent product branding or a final visual identity without a separate design decision.

## 17. Error and Edge Case Handling

Cover at least:
- Empty topic or missing configuration.
- Unsupported, corrupt, encrypted or oversized document.
- Document with no extractable text.
- Scanned PDF without OCR support.
- Extremely long topic or document.
- Gemini timeout, rate limit, quota exhaustion or provider outage.
- Invalid JSON or schema-invalid AI response.
- Fewer questions generated than requested.
- Duplicate or ambiguous questions.
- Correct answer missing or inconsistent with options.
- User navigates away during generation.
- User double-clicks Generate or Submit.
- Quiz deleted or unpublished during an attempt.
- Attempt resumed after refresh (if resume is supported).
- Unauthorized access to another user's quiz/document/attempt.
- Storage failure and database transaction failure.
- User deletes a source document associated with a quiz.

For every error, provide a safe message, preserve recoverable input and log a correlation ID.

## 18. Testing and Acceptance Criteria

### MVP acceptance criteria
1. A user can register, log in and access their own dashboard.
2. A user can generate a quiz from a topic with selected count, difficulty and question types.
3. A user can upload a supported document and generate a quiz based on extracted text.
4. The system rejects unsupported/invalid files safely.
5. Technical mode supports at least code-reading/output-prediction question generation without executing code.
6. Non-technical mode supports conceptual and scenario-based questions.
7. AI output is schema-validated before persistence.
8. User can review, edit, delete and save generated questions.
9. User can publish/start a quiz and submit answers.
10. Objective questions are graded deterministically by backend logic.
11. Results and attempt history are persisted and visible to the owner.
12. A user cannot access another user's private resources by changing IDs.
13. Gemini API key is not present in frontend code or browser network responses.
14. Automated tests cover critical backend services, API flows and primary user journeys.
15. Local environment can be started using documented commands and Docker Compose.

### Test categories
- Unit: validators, scoring, difficulty/config rules, prompt construction.
- Integration: database repositories, document extraction, Gemini adapter (mocked and controlled live smoke test).
- API: auth, ownership, quiz lifecycle, attempts and result retrieval.
- Frontend: forms, loading/error states, quiz navigation and results.
- E2E: topic-to-quiz, document-to-quiz, take-and-submit.
- Security: authorization/IDOR, upload validation, rate limiting and secret exposure.
- AI quality: correctness, relevance, ambiguity, difficulty fit, grounding and schema compliance using a curated evaluation set.

## 19. Observability and Operations

- Structured logs with timestamp, level, service, request ID and safe error codes.
- Metrics: request latency, error rate, generation latency, Gemini failure/rate-limit counts, token usage/cost where available, document processing failures and job queue depth if applicable.
- Track generation status transitions.
- Keep user-facing errors separate from internal stack traces.
- Define alert thresholds after deployment platform and expected traffic are selected.
- Provide health endpoints such as `/health/live` and `/health/ready`.
- Ensure logs do not contain secrets or sensitive source content.

## 20. Deployment Strategy — Provider Undecided

Do not choose AWS, GCP, Azure, Vercel or another provider without an explicit decision. Build for portability.

Required now:
- Dockerfile for frontend and backend.
- Docker Compose for local development, including PostgreSQL.
- `.env.example` with placeholder values only.
- Separate development, test and production configuration.
- Database migrations via Alembic.
- Health checks and graceful shutdown.
- Configurable CORS, allowed origins, upload limits, Gemini model and API key.
- Storage interface with local development implementation and an object-storage adapter boundary.
- CI workflow for lint, tests and builds.
- No provider-specific SDK in core business logic unless isolated behind an adapter.

Deployment decision to make later:
- Frontend hosting.
- Backend/API hosting.
- Worker/queue hosting if asynchronous jobs are enabled.
- Managed PostgreSQL provider.
- Object storage provider.
- Secret management.
- Logging, monitoring and alerting.
- Domain, TLS and DNS.
- Backup and restore strategy.

## 21. Delivery Phases

### Phase 0 — Discovery and Technical Foundation
- Confirm MVP boundaries and unresolved product decisions.
- Create repository structure and architecture notes.
- Define API conventions, Pydantic schemas and database entities.
- Set up Next.js, FastAPI, PostgreSQL, Docker Compose and CI.
- Add health checks, configuration and migrations.

**Exit:** Both apps run locally; database migration works; CI passes.

### Phase 1 — Authentication and Dashboard
- Registration/login/logout and protected routes.
- User profile endpoint.
- Dashboard shell and quiz listing.
- Ownership and authorization foundations.

**Exit:** User can authenticate and see an empty/recent quiz dashboard.

### Phase 2 — Quiz Creation and Topic-Based AI Generation
- Quiz configuration UI and API.
- Gemini provider adapter and prompt versioning.
- Structured output and Pydantic validation.
- Generation status and error handling.
- Persist draft quiz and questions.

**Exit:** User can generate, view and save a topic-based quiz.

### Phase 3 — Document Upload and Document-Based Generation
- Secure upload and file validation.
- PDF/DOCX/TXT extraction.
- Content normalization, limits and chunking.
- Source references and document-grounded prompts.
- Processing states and failure handling.

**Exit:** User can upload a supported document and generate a grounded quiz.

### Phase 4 — Quiz Review and Management
- Review/editor UI.
- Edit/delete questions and answer options.
- Save draft, publish, duplicate.
- Add technical and non-technical question variants.

**Exit:** User can prepare a generated quiz for use.

### Phase 5 — Quiz Taking, Scoring and Results
- Attempt lifecycle and answer persistence.
- Quiz-taking UI and submission.
- Deterministic grading for objective types.
- Results, explanations and basic breakdown.

**Exit:** User can complete a quiz and see persisted results.

### Phase 6 — Analytics, Hardening and Release Readiness
- Dashboard metrics and history.
- Security review, performance testing and accessibility checks.
- AI evaluation set and quality checks.
- Logging, metrics, backups and deployment documentation.
- Deployment provider selection and production rollout.

**Exit:** MVP acceptance criteria pass and deployment/runbook is approved.

### Phase 7 — Post-MVP Enhancements
- Timers, sharing, cohorts, question bank, exports.
- AI-assisted short-answer grading with review.
- Advanced analytics and recommendations.
- OCR and secure code execution only after dedicated design review.

## 22. Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| AI generates incorrect or ambiguous questions | Low trust and poor learning outcomes | Structured prompts, validation, review UI, evaluation dataset |
| Document contains prompt injection | Unsafe or irrelevant output | Treat source as untrusted data; isolate instructions; no privileged tools |
| Large documents exceed model context | Failed/low-quality generation | Extraction limits, chunking, relevance selection and explicit coverage strategy |
| Gemini API limits or outage | Generation unavailable | Bounded retries, clear errors, job state, provider adapter |
| Subjective grading is inconsistent | Incorrect scores | Keep manual review in MVP; add rubric-based AI grading later |
| Code execution is unsafe | Infrastructure compromise | No execution in MVP; isolated sandbox design if added |
| Deployment provider undecided | Delivery uncertainty | Docker, portable configuration, provider-neutral interfaces |
| User data leakage | Privacy/security incident | Ownership checks, private storage, secret management, security tests |

## 23. Open Decisions / Assumptions to Confirm

The following should be confirmed before or during implementation. Use the recommended default to keep development moving unless the product owner changes it.

| Decision | Recommended initial default |
|---|---|
| Product name/branding | Working name “QuizCraft AI”; replaceable |
| Authentication | Email/password; add Google sign-in later |
| Supported uploads | PDF, DOCX, TXT for MVP |
| Upload size | Start with configurable 10–20 MB limit; validate against hosting constraints |
| Languages | English for MVP |
| Question count | Configurable limit; start with 5–30 |
| Difficulty selection | Easy/Medium/Hard with configurable distribution |
| MVP question types | Single MCQ, multiple-select, True/False, scenario MCQ |
| Technical question generation | Code output prediction and code comprehension first; no execution |
| Short-answer grading | Manual review in MVP |
| Quiz audience | Self-practice initially; sharing/classroom features later |
| Attempts | Multiple attempts for self-practice |
| Timer | Off by default; add later |
| Results visibility | Show results and explanations to quiz owner/attempting user after submission |
| Document storage | Private local adapter in development; object storage in production |
| Background jobs | Design API for async jobs; choose queue when measured need/platform is known |
| SQL database | PostgreSQL |
| Deployment | Undecided; keep provider-agnostic |
| Gemini model | Configurable environment setting; select a currently supported model during implementation |
| Data retention | Define deletion and retention policy before production |

## 24. Definition of Done

A feature is complete only when:
- Acceptance criteria are met.
- Frontend and backend validation are implemented.
- Authorization and ownership are tested.
- Loading, empty, success and failure states exist.
- Unit/integration tests are added where relevant.
- API/schema documentation is updated.
- No secrets or sensitive data are committed or exposed.
- Database changes include migrations.
- The feature works using the documented local Docker-based setup.
- Known limitations are documented.

## 25. Instructions to the Implementation Team

Use this BRD as the product baseline. Do not attempt to implement every phase in one response or one code-generation pass. First inspect the repository, identify existing code and constraints, then produce an implementation plan. Implement one phase at a time, keep the application runnable, and report files changed, commands run, tests and remaining issues at the end of each phase.

When a requirement is ambiguous, use the recommended default in Section 23 and record the assumption. Ask a focused question only when proceeding would create a costly or irreversible product/architecture decision. Do not silently remove requirements. Do not claim a feature or test is complete unless it is actually implemented or executed.
