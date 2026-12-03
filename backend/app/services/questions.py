"""Question editing within a quiz: add, update, delete, regenerate (FR-REVIEW-*, FR-AI-13)."""

import asyncio
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ConflictError, NotFoundError
from app.domain.enums import Difficulty, QuestionType, SourceType, Variant
from app.domain.planning import PlannedSlot
from app.generation.grounding import SectionData
from app.generation.pipeline import GenerationError, run_pipeline
from app.generation.prompts import PROMPT_VERSION, PromptInput
from app.integrations.llm import LLMError
from app.models.quiz import Question, Quiz
from app.schemas.generation import GenerationRequest
from app.schemas.questions import QuestionInput
from app.services.context import ServiceContext
from app.services.generation import _load_sections, allowed_variants_for
from app.services.quizzes import MAX_QUESTIONS_PER_QUIZ, apply_question_input, build_question


class QuestionService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    def find(quiz: Quiz, question_id: uuid.UUID) -> Question:
        for question in quiz.questions:
            if question.id == question_id:
                return question
        raise NotFoundError("Question not found.")

    @staticmethod
    def _touch(quiz: Quiz) -> None:
        quiz.updated_at = datetime.now(UTC)

    async def add(self, quiz: Quiz, data: QuestionInput) -> Question:
        if quiz.status == "archived":
            raise ConflictError("Archived quizzes cannot be edited.", code="quiz_archived")
        if len(quiz.questions) >= MAX_QUESTIONS_PER_QUIZ:
            raise ConflictError(
                f"A quiz can have at most {MAX_QUESTIONS_PER_QUIZ} questions.",
                code="too_many_questions",
            )
        question = build_question(data, len(quiz.questions) + 1, None, {"ai_generated": False})
        quiz.questions.append(question)
        self._touch(quiz)
        await self.session.flush()
        return question

    async def update(self, quiz: Quiz, question_id: uuid.UUID, data: QuestionInput) -> Question:
        if quiz.status == "archived":
            raise ConflictError("Archived quizzes cannot be edited.", code="quiz_archived")
        question = self.find(quiz, question_id)
        apply_question_input(question, data)
        question.metadata_json = {**question.metadata_json, "edited": True}
        question.updated_at = datetime.now(UTC)
        self._touch(quiz)
        await self.session.flush()
        return question

    async def delete(self, quiz: Quiz, question_id: uuid.UUID) -> None:
        if quiz.status == "archived":
            raise ConflictError("Archived quizzes cannot be edited.", code="quiz_archived")
        question = self.find(quiz, question_id)
        if quiz.status == "published" and len(quiz.questions) == 1:
            raise ConflictError(
                "A published quiz needs at least one question. Unpublish it first.",
                code="last_question",
            )
        quiz.questions.remove(question)
        for position, remaining in enumerate(quiz.questions, start=1):
            remaining.position = position
        self._touch(quiz)
        await self.session.flush()

    async def regenerate(self, quiz: Quiz, question_id: uuid.UUID, ctx: ServiceContext) -> Question:
        """Replace one question with a fresh AI-generated one of the same type/difficulty."""
        if quiz.status == "archived":
            raise ConflictError("Archived quizzes cannot be edited.", code="quiz_archived")
        question = self.find(quiz, question_id)
        generation = quiz.settings_json.get("generation")
        config = GenerationRequest.model_validate(generation) if generation else None

        sections: list[SectionData] = []
        if quiz.source_type == SourceType.DOCUMENT.value and quiz.source_document_id:
            document, sections = await _load_sections(ctx, quiz.source_document_id)
            if document is None:
                raise ConflictError(
                    "The source document was deleted, so this question can't be regenerated.",
                    code="document_unavailable",
                )

        try:
            variant_hint: Variant | None = Variant(question.variant)
        except ValueError:
            variant_hint = None
        if variant_hint is Variant.STANDARD:
            variant_hint = None
        prompt = PromptInput(
            mode=quiz.mode,
            slots=[
                PlannedSlot(
                    1,
                    QuestionType(question.question_type),
                    Difficulty(question.difficulty),
                    variant_hint,
                )
            ],
            allowed_variants=allowed_variants_for(config, quiz.mode)
            if config
            else [question.variant],
            topic=quiz.topic or quiz.title,
            description=quiz.description,
            subject=quiz.subject,
            audience=quiz.audience,
            instructions=config.instructions if config else None,
            technical=config.technical.model_dump(exclude_none=True)
            if config and config.technical
            else None,
            title_hint=quiz.title,
            sections=sections,
        )
        others = [q.prompt for q in quiz.questions]
        try:
            result = await asyncio.wait_for(
                run_pipeline(
                    ctx.llm_provider(),
                    prompt,
                    ctx.settings,
                    existing_prompts=others,
                    metadata={"prompt_version": PROMPT_VERSION},
                ),
                timeout=ctx.settings.gemini_timeout_seconds * 2,
            )
        except LLMError as exc:
            raise AppError(
                exc.safe_message, code=exc.code, status_code=503 if exc.retryable else 502
            ) from exc
        except GenerationError as exc:
            raise AppError(exc.safe_message, code=exc.code, status_code=502) from exc
        except TimeoutError as exc:
            raise AppError(
                "Regeneration took too long. Please try again.",
                code="generation_timeout",
                status_code=504,
            ) from exc

        new = result.questions[0]
        new.data.marks = question.marks
        apply_question_input(question, new.data)
        question.source_reference_json = (
            new.source_reference.model_dump(exclude_none=True) if new.source_reference else None
        )
        question.metadata_json = {
            **new.metadata,
            "ai_generated": True,
            "regenerated_at": datetime.now(UTC).isoformat(),
        }
        question.updated_at = datetime.now(UTC)
        self._touch(quiz)
        await self.session.flush()
        return question
