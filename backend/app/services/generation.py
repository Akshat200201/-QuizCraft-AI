"""Generation jobs: create (validated, idempotent, rate-bounded), execute, retry, recover."""

import asyncio
import logging
import time
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, DomainValidationError, NotFoundError
from app.core.metrics import record_generation
from app.core.rate_limit import RateLimitedError
from app.domain.enums import (
    NON_TECHNICAL_FOCUS,
    TECHNICAL_FOCUS,
    Difficulty,
    JobStatus,
    QuizMode,
    RequestedQuestionType,
    SourceType,
    Variant,
)
from app.domain.mode_detection import detect_mode
from app.domain.planning import build_plan
from app.generation.grounding import SectionData, select_sections
from app.generation.output_schema import SCHEMA_VERSION
from app.generation.pipeline import GenerationError, run_pipeline
from app.generation.prompts import PROMPT_VERSION, PromptInput
from app.integrations.factory import provider_identity
from app.integrations.llm import LLMError
from app.models.document import Document, DocumentSection
from app.models.generation import GenerationJob
from app.models.user import User
from app.schemas.generation import (
    GenerationJobOut,
    GenerationRequest,
    JobError,
    ModeDetectRequest,
    ModeDetectResponse,
)
from app.services.context import ServiceContext
from app.services.quizzes import QuizService

logger = logging.getLogger(__name__)

ACTIVE_STATUSES = (JobStatus.QUEUED.value, JobStatus.PROCESSING.value)


def job_to_out(job: GenerationJob) -> GenerationJobOut:
    error = (
        JobError(
            code=job.error_code,
            message=job.error_message_safe or "Generation failed.",
            retryable=bool(job.retryable),
        )
        if job.status == JobStatus.FAILED.value and job.error_code
        else None
    )
    return GenerationJobOut(
        id=job.id,
        status=JobStatus(job.status),
        source_type=SourceType(job.source_type),
        quiz_id=job.quiz_id,
        document_id=job.source_document_id,
        questions_requested=job.questions_requested,
        questions_generated=job.questions_generated,
        warnings=list(job.warnings_json or []),
        error=error,
        provider=job.provider,
        model_name=job.model_name,
        prompt_version=job.prompt_version,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        latency_ms=job.latency_ms,
    )


def allowed_variants_for(config: GenerationRequest, mode: str) -> list[str]:
    if config.focus_areas:
        variants = set(config.focus_areas)
    else:
        variants = set(TECHNICAL_FOCUS if mode == "technical" else NON_TECHNICAL_FOCUS)
        variants.discard(Variant.PROGRAMMING_PROBLEM)
        if config.source_type is not SourceType.DOCUMENT:
            variants.discard(Variant.READING_COMPREHENSION)
    if RequestedQuestionType.SCENARIO_MCQ in config.question_types:
        variants.add(Variant.SCENARIO)
    return sorted(v.value for v in variants)


async def _owned_ready_document(
    session: AsyncSession, user_id: uuid.UUID, document_id: uuid.UUID
) -> Document:
    document = await session.get(Document, document_id)
    if document is None or document.user_id != user_id or document.deleted_at is not None:
        raise NotFoundError("Document not found.")
    if document.processing_status != "ready":
        raise ConflictError(
            "This document is not ready yet. Wait for processing to finish.",
            code="document_not_ready",
        )
    return document


async def _document_sample(session: AsyncSession, document_id: uuid.UUID) -> str:
    rows = await session.execute(
        select(DocumentSection.content)
        .where(DocumentSection.document_id == document_id)
        .order_by(DocumentSection.section_index)
        .limit(3)
    )
    return " ".join(r[0][:2000] for r in rows.all())


class GenerationService:
    def __init__(self, session: AsyncSession, ctx: ServiceContext) -> None:
        self.session = session
        self.ctx = ctx
        self.settings = ctx.settings

    async def detect_mode(self, user: User, body: ModeDetectRequest) -> ModeDetectResponse:
        sample = ""
        if body.document_id:
            document = await self.session.get(Document, body.document_id)
            if document is None or document.user_id != user.id or document.deleted_at:
                raise NotFoundError("Document not found.")
            sample = await _document_sample(self.session, document.id)
        suggestion = detect_mode(body.topic, body.description, body.subject, sample)
        return ModeDetectResponse(
            mode=suggestion.mode,
            confidence=suggestion.confidence,
            matched_terms=suggestion.matched_terms,
        )

    async def _validate(self, user: User, config: GenerationRequest) -> tuple[str, Document | None]:
        s = self.settings
        if not s.quiz_min_questions <= config.question_count <= s.quiz_max_questions:
            raise DomainValidationError(
                f"Choose between {s.quiz_min_questions} and {s.quiz_max_questions} questions.",
                code="invalid_question_count",
            )
        document = None
        sample = ""
        if config.source_type is SourceType.DOCUMENT and config.document_id:
            document = await _owned_ready_document(self.session, user.id, config.document_id)
            sample = await _document_sample(self.session, document.id)

        mode = config.mode.value
        if config.mode is QuizMode.AUTO:
            mode = detect_mode(config.topic, config.description, config.subject, sample).mode.value

        focus = set(config.focus_areas)
        if mode == "non_technical" and focus & (TECHNICAL_FOCUS - NON_TECHNICAL_FOCUS):
            raise DomainValidationError(
                "Technical focus areas (code, SQL, debugging…) need Technical mode.",
                code="incompatible_settings",
            )
        if Variant.READING_COMPREHENSION in focus and config.source_type is not SourceType.DOCUMENT:
            raise DomainValidationError(
                "Reading comprehension is only available for document-based quizzes.",
                code="incompatible_settings",
            )
        return mode, document

    async def find_by_key(self, user_id: uuid.UUID, idempotency_key: str) -> GenerationJob | None:
        result: GenerationJob | None = await self.session.scalar(
            select(GenerationJob).where(
                GenerationJob.user_id == user_id, GenerationJob.idempotency_key == idempotency_key
            )
        )
        return result

    async def create(
        self, user: User, config: GenerationRequest, idempotency_key: str | None
    ) -> tuple[GenerationJob, bool]:
        """Returns (job, created). A repeated idempotency key returns the original job."""
        if idempotency_key:
            existing = await self.find_by_key(user.id, idempotency_key)
            if existing:
                return existing, False

        mode, document = await self._validate(user, config)

        active = await self.session.scalar(
            select(func.count(GenerationJob.id)).where(
                GenerationJob.user_id == user.id, GenerationJob.status.in_(ACTIVE_STATUSES)
            )
        )
        if (active or 0) >= self.settings.generation_max_active_jobs_per_user:
            raise RateLimitedError(
                "You already have quizzes generating. Wait for them to finish and try again.",
                code="too_many_active_jobs",
            )

        provider, model = provider_identity(self.settings)
        job = GenerationJob(
            user_id=user.id,
            source_type=config.source_type.value,
            source_document_id=document.id if document else None,
            status=JobStatus.QUEUED.value,
            provider=provider,
            model_name=model,
            prompt_version=PROMPT_VERSION,
            schema_version=SCHEMA_VERSION,
            request_config_json={**config.model_dump(mode="json"), "resolved_mode": mode},
            idempotency_key=idempotency_key,
            questions_requested=config.question_count,
            warnings_json=[],
        )
        self.session.add(job)
        await self.session.flush()
        # Commit before scheduling so the background task can see the row.
        await self.session.commit()
        self.schedule(job.id)
        logger.info(
            "generation_job_created",
            extra={"job_id": str(job.id), "source_type": job.source_type, "mode": mode},
        )
        return job, True

    async def get(self, user: User, job_id: uuid.UUID) -> GenerationJob:
        job = await self.session.get(GenerationJob, job_id, populate_existing=True)
        if job is None or job.user_id != user.id:
            raise NotFoundError("Generation job not found.")
        return job

    async def retry(self, user: User, job_id: uuid.UUID) -> GenerationJob:
        job = await self.get(user, job_id)
        if job.status != JobStatus.FAILED.value or not job.retryable:
            raise ConflictError("Only failed, retryable jobs can be retried.", code="not_retryable")
        job.status = JobStatus.QUEUED.value
        job.error_code = None
        job.error_message_safe = None
        job.retryable = None
        job.started_at = None
        job.completed_at = None
        job.latency_ms = None
        job.warnings_json = []
        await self.session.commit()
        self.schedule(job.id)
        return job

    def schedule(self, job_id: uuid.UUID) -> None:
        self.ctx.runner.submit(
            f"generation:{job_id}", lambda: execute_generation_job(self.ctx, job_id)
        )


# --------------------------------------------------------------------------- execution


async def _mark_failed(
    ctx: ServiceContext, job_id: uuid.UUID, code: str, message: str, retryable: bool, started: float
) -> None:
    async with ctx.session_factory() as session:
        await session.execute(
            update(GenerationJob)
            .where(GenerationJob.id == job_id)
            .values(
                status=JobStatus.FAILED.value,
                error_code=code,
                error_message_safe=message[:500],
                retryable=retryable,
                completed_at=datetime.now(UTC),
                latency_ms=int((time.perf_counter() - started) * 1000),
            )
        )
        await session.commit()
    record_generation("failed", code)
    logger.warning(
        "generation_job_failed", extra={"job_id": str(job_id), "code": code, "retryable": retryable}
    )


async def _load_sections(
    ctx: ServiceContext, document_id: uuid.UUID
) -> tuple[Document | None, list[SectionData]]:
    async with ctx.session_factory() as session:
        document = await session.get(Document, document_id)
        if document is None or document.deleted_at is not None:
            return None, []
        rows = await session.execute(
            select(DocumentSection)
            .where(DocumentSection.document_id == document_id)
            .order_by(DocumentSection.section_index)
        )
        sections = [
            SectionData(s.section_index, s.page_number, s.heading, s.content)
            for s in rows.scalars().all()
        ]
        return document, sections


async def execute_generation_job(ctx: ServiceContext, job_id: uuid.UUID) -> None:
    started = time.perf_counter()
    async with ctx.session_factory() as session:
        job = await session.get(GenerationJob, job_id, with_for_update=True)
        if job is None or job.status != JobStatus.QUEUED.value:
            return
        job.status = JobStatus.PROCESSING.value
        job.started_at = datetime.now(UTC)
        raw_config: dict[str, Any] = dict(job.request_config_json)
        owner_id = job.user_id
        await session.commit()

    mode = raw_config.pop("resolved_mode")
    config = GenerationRequest.model_validate(raw_config)
    settings = ctx.settings

    try:
        warnings: list[str] = []
        sections: list[SectionData] = []
        document: Document | None = None
        if config.source_type is SourceType.DOCUMENT and config.document_id:
            document, all_sections = await _load_sections(ctx, config.document_id)
            if document is None or not all_sections:
                raise GenerationError(
                    "document_unavailable",
                    "The source document is no longer available.",
                    retryable=False,
                )
            focus = " ".join(filter(None, [config.topic, config.description, config.instructions]))
            sections, truncated = select_sections(
                all_sections, settings.max_source_chars_per_prompt, focus
            )
            if truncated:
                warnings.append(
                    f"Large document: questions are based on {len(sections)} of "
                    f"{len(all_sections)} sections that fit the AI context limit."
                )

        prompt = PromptInput(
            mode=mode,
            slots=build_plan(
                config.question_count,
                {
                    Difficulty.EASY: config.difficulty.easy,
                    Difficulty.MEDIUM: config.difficulty.medium,
                    Difficulty.HARD: config.difficulty.hard,
                },
                config.question_types,
            ),
            allowed_variants=allowed_variants_for(config, mode),
            topic=config.topic,
            description=config.description,
            subject=config.subject,
            audience=config.audience,
            instructions=config.instructions,
            technical=config.technical.model_dump(exclude_none=True)
            if config.technical and mode == "technical"
            else None,
            title_hint=config.title,
            sections=sections,
        )
        provider = ctx.llm_provider()
        result = await asyncio.wait_for(
            run_pipeline(
                provider,
                prompt,
                settings,
                metadata={"provider": provider.name, "prompt_version": PROMPT_VERSION},
            ),
            timeout=settings.generation_job_timeout_seconds,
        )
        warnings.extend(result.warnings)

        title = (
            config.title
            or result.quiz_title
            or config.topic
            or (document.original_filename if document else None)
            or "Untitled quiz"
        )
        async with ctx.session_factory() as session:
            quiz = await QuizService(session).create_generated(
                owner_id=owner_id,
                title=title,
                mode=mode,
                source_type=config.source_type.value,
                source_document_id=document.id if document else None,
                topic=config.topic,
                description=config.description,
                subject=config.subject,
                audience=config.audience,
                settings={
                    "ai_generated": True,
                    "generation_job_id": str(job_id),
                    "generation": config.model_dump(mode="json"),
                    "warnings": warnings,
                },
                questions=result.questions,
            )
            job = await session.get(GenerationJob, job_id)
            assert job is not None  # noqa: S101 - row was locked/updated above
            job.status = JobStatus.COMPLETED.value
            job.quiz_id = quiz.id
            job.questions_generated = len(result.questions)
            job.warnings_json = warnings
            job.provider_calls = result.provider_calls
            job.input_tokens = result.input_tokens or None
            job.output_tokens = result.output_tokens or None
            job.model_name = (result.model or job.model_name)[:80]
            job.completed_at = datetime.now(UTC)
            job.latency_ms = int((time.perf_counter() - started) * 1000)
            await session.commit()
        record_generation(
            "completed",
            input_tokens=result.input_tokens or 0,
            output_tokens=result.output_tokens or 0,
        )
        logger.info(
            "generation_job_completed",
            extra={
                "job_id": str(job_id),
                "questions": len(result.questions),
                "provider_calls": result.provider_calls,
                "latency_ms": int((time.perf_counter() - started) * 1000),
            },
        )
    except LLMError as exc:
        logger.warning("generation_provider_error", extra={"detail": exc.detail[:200]})
        await _mark_failed(ctx, job_id, exc.code, exc.safe_message, exc.retryable, started)
    except GenerationError as exc:
        await _mark_failed(ctx, job_id, exc.code, exc.safe_message, exc.retryable, started)
    except TimeoutError:
        await _mark_failed(
            ctx,
            job_id,
            "generation_timeout",
            "Generation took too long and was stopped. Try fewer questions or try again.",
            True,
            started,
        )
    except Exception:
        logger.exception("generation_job_error", extra={"job_id": str(job_id)})
        await _mark_failed(
            ctx, job_id, "internal_error", "Something went wrong while generating.", True, started
        )


async def recover_interrupted_jobs(ctx: ServiceContext) -> int:
    """Fail jobs left queued/processing by a previous process (restart-safe state)."""
    async with ctx.session_factory() as session:
        result = await session.execute(
            update(GenerationJob)
            .where(GenerationJob.status.in_(ACTIVE_STATUSES))
            .values(
                status=JobStatus.FAILED.value,
                error_code="interrupted",
                error_message_safe="Generation was interrupted. Please retry.",
                retryable=True,
                completed_at=datetime.now(UTC),
            )
        )
        await session.commit()
        return int(getattr(result, "rowcount", 0) or 0)
