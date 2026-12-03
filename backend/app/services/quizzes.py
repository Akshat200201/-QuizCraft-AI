"""Quiz lifecycle: creation, listing, ownership-scoped access, publish, duplicate, delete."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import ConflictError, NotFoundError
from app.domain.enums import QuizStatus
from app.generation.validation import PreparedQuestion
from app.models.attempt import QuizAttempt
from app.models.document import Document
from app.models.quiz import Question, QuestionOption, Quiz
from app.schemas.common import Page, PageParams
from app.schemas.questions import (
    OptionOut,
    QuestionInput,
    QuestionOut,
    SourceReference,
    answer_key_for,
)
from app.schemas.quizzes import (
    QuizCreate,
    QuizDetail,
    QuizListFilters,
    QuizSummary,
    QuizUpdate,
    SourceDocumentRef,
)

MAX_QUESTIONS_PER_QUIZ = 100


# --------------------------------------------------------------------------- mapping


def build_question(
    data: QuestionInput,
    position: int,
    source_reference: SourceReference | None = None,
    metadata: dict[str, Any] | None = None,
) -> Question:
    question = Question(id=uuid.uuid4(), position=position)
    apply_question_input(question, data)
    question.source_reference_json = (
        source_reference.model_dump(exclude_none=True) if source_reference else None
    )
    question.metadata_json = metadata or {}
    return question


def apply_question_input(question: Question, data: QuestionInput) -> None:
    """Overwrite editable fields. Options are always replaced (new IDs); attempts are
    unaffected because they grade against their own snapshot."""
    question.question_type = data.question_type.value
    question.variant = data.variant.value
    question.difficulty = data.difficulty.value
    question.prompt = data.prompt
    question.context = data.context
    question.code_language = data.code_language
    question.code_snippet = data.code_snippet
    question.marks = data.marks
    question.explanation = data.explanation
    options = [
        QuestionOption(id=uuid.uuid4(), position=i, option_text=o.text)
        for i, o in enumerate(data.options)
    ]
    question.options = options
    question.answer_key_json = answer_key_for(data, [o.id for o in options])


def question_to_input(question: Question) -> QuestionInput:
    key = question.answer_key_json
    option_ids = [str(o.id) for o in question.options]
    correct = set(key.get("option_ids", []))
    return QuestionInput.model_validate(
        {
            "question_type": question.question_type,
            "variant": question.variant,
            "difficulty": question.difficulty,
            "prompt": question.prompt,
            "context": question.context,
            "code_language": question.code_language,
            "code_snippet": question.code_snippet,
            "options": [{"text": o.option_text} for o in question.options],
            "correct_option_indexes": [i for i, oid in enumerate(option_ids) if oid in correct],
            "correct_boolean": key.get("value"),
            "model_answer": key.get("model_answer"),
            "rubric": key.get("rubric", []),
            "explanation": question.explanation,
            "marks": question.marks,
        }
    )


def question_to_out(question: Question) -> QuestionOut:
    key = question.answer_key_json
    source = question.source_reference_json
    return QuestionOut(
        id=question.id,
        position=question.position,
        question_type=question.question_type,
        variant=question.variant,
        difficulty=question.difficulty,
        prompt=question.prompt,
        context=question.context,
        code_language=question.code_language,
        code_snippet=question.code_snippet,
        options=[OptionOut(id=o.id, text=o.option_text) for o in question.options],
        correct_option_ids=[uuid.UUID(x) for x in key.get("option_ids", [])],
        correct_boolean=key.get("value"),
        model_answer=key.get("model_answer"),
        rubric=list(key.get("rubric", [])),
        explanation=question.explanation,
        marks=question.marks,
        source_reference=SourceReference.model_validate(source) if source else None,
        ai_generated=bool(question.metadata_json.get("ai_generated")),
        updated_at=question.updated_at,
    )


def _summary(quiz: Quiz, question_count: int) -> QuizSummary:
    return QuizSummary(
        id=quiz.id,
        title=quiz.title,
        status=QuizStatus(quiz.status),
        mode=quiz.mode,
        source_type=quiz.source_type,
        topic=quiz.topic,
        subject=quiz.subject,
        question_count=question_count,
        created_at=quiz.created_at,
        updated_at=quiz.updated_at,
        published_at=quiz.published_at,
    )


# --------------------------------------------------------------------------- service


class QuizService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _owned(self, owner_id: uuid.UUID) -> Select[Quiz]:
        return select(Quiz).where(Quiz.owner_user_id == owner_id)

    async def list_quizzes(
        self, owner_id: uuid.UUID, filters: QuizListFilters, page: PageParams
    ) -> Page[QuizSummary]:
        count_sq = (
            select(func.count(Question.id))
            .where(Question.quiz_id == Quiz.id)
            .correlate(Quiz)
            .scalar_subquery()
        )
        stmt = select(Quiz, count_sq).where(Quiz.owner_user_id == owner_id)
        if filters.status:
            stmt = stmt.where(Quiz.status == filters.status.value)
        else:
            stmt = stmt.where(Quiz.status != QuizStatus.ARCHIVED.value)
        if filters.source_type:
            stmt = stmt.where(Quiz.source_type == filters.source_type.value)
        if filters.search:
            pattern = f"%{filters.search.replace('%', r'\%').replace('_', r'\_')}%"
            stmt = stmt.where(
                or_(
                    Quiz.title.ilike(pattern),
                    Quiz.topic.ilike(pattern),
                    Quiz.subject.ilike(pattern),
                )
            )
        total = await self.session.scalar(select(func.count()).select_from(stmt.subquery()))
        rows = await self.session.execute(
            stmt.order_by(Quiz.updated_at.desc(), Quiz.id).offset(page.offset).limit(page.page_size)
        )
        items = [_summary(quiz, count) for quiz, count in rows.all()]
        return Page(items=items, page=page.page, page_size=page.page_size, total=total or 0)

    async def get_owned(
        self, owner_id: uuid.UUID, quiz_id: uuid.UUID, *, for_update: bool = False
    ) -> Quiz:
        stmt = (
            self._owned(owner_id)
            .where(Quiz.id == quiz_id)
            .options(selectinload(Quiz.questions))
            .execution_options(populate_existing=True)
        )
        if for_update:
            stmt = stmt.with_for_update(of=Quiz)
        quiz = (await self.session.execute(stmt)).scalar_one_or_none()
        if quiz is None:
            raise NotFoundError("Quiz not found.")
        return quiz

    async def detail(self, quiz: Quiz) -> QuizDetail:
        attempt_count = await self.session.scalar(
            select(func.count(QuizAttempt.id)).where(QuizAttempt.quiz_id == quiz.id)
        )
        source: SourceDocumentRef | None = None
        if quiz.source_type == "document":
            document = (
                await self.session.get(Document, quiz.source_document_id)
                if quiz.source_document_id
                else None
            )
            source = SourceDocumentRef(
                id=document.id if document else None,
                filename=document.original_filename if document else None,
                available=bool(document and document.deleted_at is None),
            )
        questions = [question_to_out(q) for q in quiz.questions]
        return QuizDetail(
            **_summary(quiz, len(questions)).model_dump(),
            description=quiz.description,
            audience=quiz.audience,
            settings=quiz.settings_json,
            source_document=source,
            questions=questions,
            total_marks=sum(q.marks for q in questions),
            attempt_count=attempt_count or 0,
        )

    async def create_manual(self, owner_id: uuid.UUID, body: QuizCreate) -> Quiz:
        quiz = Quiz(
            owner_user_id=owner_id,
            title=body.title,
            description=body.description,
            topic=body.topic,
            subject=body.subject,
            audience=body.audience,
            mode=body.mode.value if body.mode.value != "auto" else "non_technical",
            source_type="manual",
            status=QuizStatus.DRAFT.value,
            settings_json={"ai_generated": False},
            questions=[],
        )
        self.session.add(quiz)
        await self.session.flush()
        return quiz

    async def create_generated(
        self,
        *,
        owner_id: uuid.UUID,
        title: str,
        mode: str,
        source_type: str,
        source_document_id: uuid.UUID | None,
        topic: str | None,
        description: str | None,
        subject: str | None,
        audience: str | None,
        settings: dict[str, Any],
        questions: list[PreparedQuestion],
    ) -> Quiz:
        quiz = Quiz(
            owner_user_id=owner_id,
            title=title[:200],
            description=description,
            topic=topic,
            subject=subject,
            audience=audience,
            mode=mode,
            source_type=source_type,
            source_document_id=source_document_id,
            status=QuizStatus.DRAFT.value,
            settings_json=settings,
            questions=[
                build_question(
                    q.data, i + 1, q.source_reference, {**q.metadata, "ai_generated": True}
                )
                for i, q in enumerate(questions)
            ],
        )
        self.session.add(quiz)
        await self.session.flush()
        return quiz

    async def update(self, quiz: Quiz, body: QuizUpdate) -> Quiz:
        changes = body.model_dump(exclude_unset=True)
        if "title" in changes and changes["title"] is None:
            raise ConflictError("A quiz must have a title.", code="title_required")
        for field_name, value in changes.items():
            if field_name == "mode" and value is not None:
                value = value.value if value.value != "auto" else quiz.mode
            setattr(quiz, field_name, value)
        quiz.updated_at = datetime.now(UTC)
        return quiz

    async def publish(self, quiz: Quiz) -> Quiz:
        if quiz.status == QuizStatus.ARCHIVED.value:
            raise ConflictError("Archived quizzes cannot be published.", code="quiz_archived")
        if not quiz.questions:
            raise ConflictError(
                "Add at least one question before publishing.", code="quiz_has_no_questions"
            )
        # Re-validate every stored question with the same rules used on input.
        for question in quiz.questions:
            question_to_input(question)
        quiz.status = QuizStatus.PUBLISHED.value
        quiz.published_at = quiz.published_at or datetime.now(UTC)
        quiz.updated_at = datetime.now(UTC)
        return quiz

    async def unpublish(self, quiz: Quiz) -> Quiz:
        if quiz.status != QuizStatus.PUBLISHED.value:
            raise ConflictError("Only published quizzes can be moved back to draft.")
        quiz.status = QuizStatus.DRAFT.value
        quiz.updated_at = datetime.now(UTC)
        return quiz

    async def duplicate(self, quiz: Quiz) -> Quiz:
        copy = Quiz(
            owner_user_id=quiz.owner_user_id,
            title=f"Copy of {quiz.title}"[:200],
            description=quiz.description,
            topic=quiz.topic,
            subject=quiz.subject,
            audience=quiz.audience,
            mode=quiz.mode,
            source_type=quiz.source_type,
            source_document_id=quiz.source_document_id,
            status=QuizStatus.DRAFT.value,
            settings_json={**quiz.settings_json, "duplicated_from": str(quiz.id)},
            questions=[
                build_question(
                    question_to_input(q),
                    q.position,
                    SourceReference.model_validate(q.source_reference_json)
                    if q.source_reference_json
                    else None,
                    dict(q.metadata_json),
                )
                for q in quiz.questions
            ],
        )
        self.session.add(copy)
        await self.session.flush()
        return copy

    async def delete(self, quiz: Quiz) -> str:
        """Hard-delete quizzes without attempts; archive those with history."""
        attempts = await self.session.scalar(
            select(func.count(QuizAttempt.id)).where(QuizAttempt.quiz_id == quiz.id)
        )
        if attempts:
            quiz.status = QuizStatus.ARCHIVED.value
            quiz.updated_at = datetime.now(UTC)
            return "archived"
        await self.session.delete(quiz)
        return "deleted"
