"""Attempt schemas. Taking views never include answer keys (BRD §9.6, §10)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.domain.enums import Difficulty, QuestionType, Variant
from app.schemas.questions import OptionOut, SourceReference

AttemptStatus = Literal["in_progress", "graded", "needs_review"]
QuestionOutcome = Literal["correct", "incorrect", "unanswered", "pending_review"]


class AnswerInput(BaseModel):
    """An answer to one question. All fields empty clears the answer."""

    model_config = ConfigDict(extra="forbid")

    option_ids: list[uuid.UUID] | None = Field(default=None, max_length=8)
    value: bool | None = None
    text: Annotated[str, StringConstraints(max_length=5000)] | None = None


class AnswerOut(BaseModel):
    option_ids: list[uuid.UUID] | None = None
    value: bool | None = None
    text: str | None = None


class TakingQuestion(BaseModel):
    id: uuid.UUID
    position: int
    question_type: QuestionType
    variant: Variant
    difficulty: Difficulty
    prompt: str
    context: str | None
    code_language: str | None
    code_snippet: str | None
    options: list[OptionOut]
    marks: int


class AttemptSummary(BaseModel):
    id: uuid.UUID
    quiz_id: uuid.UUID
    quiz_title: str
    status: AttemptStatus
    started_at: datetime
    submitted_at: datetime | None
    score: float | None
    max_score: float | None
    percentage: float | None
    question_count: int
    answered_count: int


class AttemptDetail(AttemptSummary):
    quiz_description: str | None
    questions: list[TakingQuestion]
    answers: dict[str, AnswerOut]


class BreakdownRow(BaseModel):
    key: str
    total: int
    correct: int
    incorrect: int
    unanswered: int
    pending_review: int
    marks: float
    max_marks: float
    percentage: float | None


class ResultQuestion(TakingQuestion):
    outcome: QuestionOutcome
    your_answer: AnswerOut | None
    correct_option_ids: list[uuid.UUID]
    correct_boolean: bool | None
    model_answer: str | None
    rubric: list[str]
    explanation: str
    marks_awarded: float | None
    source_reference: SourceReference | None


class AttemptResult(AttemptSummary):
    correct_count: int
    incorrect_count: int
    unanswered_count: int
    pending_review_count: int
    by_difficulty: list[BreakdownRow]
    by_type: list[BreakdownRow]
    questions: list[ResultQuestion]
