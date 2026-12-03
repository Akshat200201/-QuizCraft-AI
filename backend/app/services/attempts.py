"""Quiz attempts: start/resume, save answers, submit + deterministic grading, results."""

import logging
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, DomainValidationError, NotFoundError
from app.domain.enums import QuestionType, QuizStatus
from app.domain.grading import Tally, grade_attempt
from app.models.attempt import AttemptAnswer, QuizAttempt
from app.models.quiz import Question, Quiz
from app.schemas.attempts import (
    AnswerInput,
    AnswerOut,
    AttemptDetail,
    AttemptResult,
    AttemptSummary,
    BreakdownRow,
    ResultQuestion,
    TakingQuestion,
)
from app.schemas.common import Page, PageParams
from app.schemas.questions import OptionOut, SourceReference
from app.services.quizzes import QuizService

logger = logging.getLogger(__name__)

DIFFICULTY_ORDER = ["easy", "medium", "hard"]
TYPE_ORDER = [t.value for t in QuestionType]


def snapshot_question(question: Question) -> dict[str, Any]:
    """Freeze everything needed to render and grade the question later."""
    return {
        "id": str(question.id),
        "position": question.position,
        "question_type": question.question_type,
        "variant": question.variant,
        "difficulty": question.difficulty,
        "prompt": question.prompt,
        "context": question.context,
        "code_language": question.code_language,
        "code_snippet": question.code_snippet,
        "options": [{"id": str(o.id), "text": o.option_text} for o in question.options],
        "answer_key": question.answer_key_json,
        "explanation": question.explanation,
        "marks": question.marks,
        "source_reference": question.source_reference_json,
    }


def _taking(q: dict[str, Any]) -> TakingQuestion:
    return TakingQuestion(
        id=uuid.UUID(q["id"]),
        position=q["position"],
        question_type=q["question_type"],
        variant=q["variant"],
        difficulty=q["difficulty"],
        prompt=q["prompt"],
        context=q.get("context"),
        code_language=q.get("code_language"),
        code_snippet=q.get("code_snippet"),
        options=[OptionOut(id=uuid.UUID(o["id"]), text=o["text"]) for o in q["options"]],
        marks=q["marks"],
    )


def _num(value: Decimal | None) -> float | None:
    return float(value) if value is not None else None


def _answer_out(data: dict[str, Any]) -> AnswerOut:
    return AnswerOut.model_validate(data)


def _summary(attempt: QuizAttempt, answered: int) -> dict[str, Any]:
    return {
        "id": attempt.id,
        "quiz_id": attempt.quiz_id,
        "quiz_title": attempt.quiz_title,
        "status": attempt.status,
        "started_at": attempt.started_at,
        "submitted_at": attempt.submitted_at,
        "score": _num(attempt.score),
        "max_score": _num(attempt.max_score),
        "percentage": _num(attempt.percentage),
        "question_count": len(attempt.questions_snapshot_json),
        "answered_count": answered,
    }


def _breakdown(tallies: dict[str, Tally], order: list[str]) -> list[BreakdownRow]:
    keys = sorted(tallies, key=lambda k: order.index(k) if k in order else len(order))
    return [
        BreakdownRow(
            key=k,
            total=t.total,
            correct=t.correct,
            incorrect=t.incorrect,
            unanswered=t.unanswered,
            pending_review=t.pending_review,
            marks=t.marks,
            max_marks=t.max_marks,
            percentage=t.percentage,
        )
        for k, t in ((k, tallies[k]) for k in keys)
    ]


def _validate_answer(question: dict[str, Any], body: AnswerInput) -> dict[str, Any] | None:
    """Normalise an answer for the question type; ``None`` means clear it."""
    qtype = question["question_type"]
    if qtype in (QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_SELECT):
        if body.value is not None or body.text is not None:
            raise DomainValidationError("Choose from the listed options.", code="invalid_answer")
        ids = [str(x) for x in body.option_ids or []]
        if not ids:
            return None
        valid = {o["id"] for o in question["options"]}
        if len(set(ids)) != len(ids) or any(i not in valid for i in ids):
            raise DomainValidationError(
                "That option doesn't belong to this question.", code="invalid_answer"
            )
        if qtype == QuestionType.SINGLE_CHOICE and len(ids) != 1:
            raise DomainValidationError("Choose exactly one option.", code="invalid_answer")
        return {"option_ids": ids}
    if qtype == QuestionType.TRUE_FALSE:
        if body.option_ids or body.text is not None:
            raise DomainValidationError("Answer true or false.", code="invalid_answer")
        return None if body.value is None else {"value": body.value}
    if body.option_ids or body.value is not None:
        raise DomainValidationError("Type your answer.", code="invalid_answer")
    text = (body.text or "").strip()
    return {"text": text} if text else None


class AttemptService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def start(self, user_id: uuid.UUID, quiz_id: uuid.UUID) -> tuple[QuizAttempt, bool]:
        """Resume the user's in-progress attempt for the quiz, or start a new one."""
        quiz: Quiz = await QuizService(self.session).get_owned(user_id, quiz_id, for_update=True)
        existing = await self.session.scalar(
            select(QuizAttempt).where(
                QuizAttempt.quiz_id == quiz.id,
                QuizAttempt.user_id == user_id,
                QuizAttempt.status == "in_progress",
            )
        )
        if existing is not None:
            return existing, False
        if quiz.status != QuizStatus.PUBLISHED:
            raise ConflictError("Publish this quiz before taking it.", code="quiz_not_published")
        if not quiz.questions:
            raise ConflictError("This quiz has no questions.", code="quiz_has_no_questions")
        attempt = QuizAttempt(
            quiz_id=quiz.id,
            user_id=user_id,
            status="in_progress",
            quiz_title=quiz.title,
            questions_snapshot_json=[snapshot_question(q) for q in quiz.questions],
        )
        self.session.add(attempt)
        await self.session.commit()
        await self.session.refresh(attempt)
        logger.info("attempt_started", extra={"attempt_id": str(attempt.id)})
        return attempt, True

    async def get_owned(
        self, user_id: uuid.UUID, attempt_id: uuid.UUID, *, for_update: bool = False
    ) -> QuizAttempt:
        stmt = select(QuizAttempt).where(
            QuizAttempt.id == attempt_id, QuizAttempt.user_id == user_id
        )
        if for_update:
            stmt = stmt.with_for_update()
        attempt = await self.session.scalar(stmt)
        if attempt is None:
            raise NotFoundError("Attempt not found.")
        return attempt

    async def _answers(self, attempt_id: uuid.UUID) -> list[AttemptAnswer]:
        rows = await self.session.scalars(
            select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt_id)
        )
        return list(rows)

    async def detail(self, attempt: QuizAttempt) -> AttemptDetail:
        answers = await self._answers(attempt.id)
        quiz = await self.session.get(Quiz, attempt.quiz_id)
        return AttemptDetail(
            **_summary(attempt, len(answers)),
            quiz_description=quiz.description if quiz else None,
            questions=[_taking(q) for q in attempt.questions_snapshot_json],
            answers={str(a.question_id): _answer_out(a.answer_json) for a in answers},
        )

    async def save_answer(
        self, attempt: QuizAttempt, question_id: uuid.UUID, body: AnswerInput
    ) -> AnswerOut | None:
        if attempt.status != "in_progress":
            raise ConflictError(
                "This attempt has already been submitted.", code="attempt_submitted"
            )
        question = next(
            (q for q in attempt.questions_snapshot_json if q["id"] == str(question_id)), None
        )
        if question is None:
            raise NotFoundError("Question not found in this attempt.")
        normalised = _validate_answer(question, body)
        existing = await self.session.scalar(
            select(AttemptAnswer).where(
                AttemptAnswer.attempt_id == attempt.id, AttemptAnswer.question_id == question_id
            )
        )
        if normalised is None:
            if existing is not None:
                await self.session.delete(existing)
        elif existing is not None:
            existing.answer_json = normalised
            existing.answered_at = datetime.now(UTC)
        else:
            self.session.add(
                AttemptAnswer(
                    attempt_id=attempt.id,
                    question_id=question_id,
                    answer_json=normalised,
                    position=question["position"],
                )
            )
        await self.session.commit()
        return _answer_out(normalised) if normalised else None

    async def submit(self, attempt: QuizAttempt) -> QuizAttempt:
        """Grade and finalise. Idempotent: a second submit returns the stored result.

        The caller loads the attempt ``FOR UPDATE`` so concurrent submits serialise.
        """
        if attempt.status != "in_progress":
            return attempt
        answers = await self._answers(attempt.id)
        by_question = {str(a.question_id): a for a in answers}
        report = grade_attempt(
            attempt.questions_snapshot_json,
            {qid: a.answer_json for qid, a in by_question.items()},
        )
        for graded in report.graded:
            row = by_question.get(graded.question_id)
            if row is not None:
                row.is_correct = graded.is_correct
                row.marks_awarded = (
                    Decimal(str(graded.marks_awarded)) if graded.marks_awarded is not None else None
                )
        overall = report.overall
        attempt.score = Decimal(str(overall.marks))
        attempt.max_score = Decimal(str(overall.max_marks))
        pct = overall.percentage
        attempt.percentage = Decimal(str(pct)) if pct is not None else None
        attempt.status = "needs_review" if report.needs_review else "graded"
        attempt.grading_status = "partial" if report.needs_review else "complete"
        attempt.breakdown_json = {
            "correct": overall.correct,
            "incorrect": overall.incorrect,
            "unanswered": overall.unanswered,
            "pending_review": overall.pending_review,
        }
        attempt.submitted_at = datetime.now(UTC)
        await self.session.commit()
        logger.info(
            "attempt_submitted",
            extra={"attempt_id": str(attempt.id), "status": attempt.status, "percentage": pct},
        )
        return attempt

    async def result(self, attempt: QuizAttempt) -> AttemptResult:
        if attempt.status == "in_progress":
            raise ConflictError("Submit the attempt to see results.", code="attempt_not_submitted")
        answers = {str(a.question_id): a.answer_json for a in await self._answers(attempt.id)}
        report = grade_attempt(attempt.questions_snapshot_json, answers)
        graded = {g.question_id: g for g in report.graded}
        questions: list[ResultQuestion] = []
        for q in attempt.questions_snapshot_json:
            g = graded[q["id"]]
            key = q.get("answer_key") or {}
            source = q.get("source_reference")
            questions.append(
                ResultQuestion(
                    **_taking(q).model_dump(),
                    outcome=g.outcome,
                    your_answer=_answer_out(answers[q["id"]]) if q["id"] in answers else None,
                    correct_option_ids=[uuid.UUID(x) for x in key.get("option_ids", [])],
                    correct_boolean=key.get("value"),
                    model_answer=key.get("model_answer"),
                    rubric=list(key.get("rubric", [])),
                    explanation=q.get("explanation") or "",
                    marks_awarded=g.marks_awarded,
                    source_reference=SourceReference.model_validate(source) if source else None,
                )
            )
        overall = report.overall
        return AttemptResult(
            **_summary(attempt, len(answers)),
            correct_count=overall.correct,
            incorrect_count=overall.incorrect,
            unanswered_count=overall.unanswered,
            pending_review_count=overall.pending_review,
            by_difficulty=_breakdown(report.by_difficulty, DIFFICULTY_ORDER),
            by_type=_breakdown(report.by_type, TYPE_ORDER),
            questions=questions,
        )

    async def history(
        self,
        user_id: uuid.UUID,
        page: PageParams,
        quiz_id: uuid.UUID | None = None,
        submitted_only: bool = False,
    ) -> Page[AttemptSummary]:
        base = select(QuizAttempt).where(QuizAttempt.user_id == user_id)
        if quiz_id:
            base = base.where(QuizAttempt.quiz_id == quiz_id)
        if submitted_only:
            base = base.where(QuizAttempt.status != "in_progress")
        total = await self.session.scalar(select(func.count()).select_from(base.subquery()))
        attempts = list(
            await self.session.scalars(
                base.order_by(QuizAttempt.started_at.desc())
                .offset(page.offset)
                .limit(page.page_size)
            )
        )
        counts: dict[uuid.UUID, int] = {}
        if attempts:
            rows = await self.session.execute(
                select(AttemptAnswer.attempt_id, func.count(AttemptAnswer.id))
                .where(AttemptAnswer.attempt_id.in_([a.id for a in attempts]))
                .group_by(AttemptAnswer.attempt_id)
            )
            counts = {aid: int(n) for aid, n in rows.all()}
        return Page(
            items=[AttemptSummary(**_summary(a, counts.get(a.id, 0))) for a in attempts],
            page=page.page,
            page_size=page.page_size,
            total=int(total or 0),
        )
