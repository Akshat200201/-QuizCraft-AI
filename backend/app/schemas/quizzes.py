import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.domain.enums import QuizMode, QuizStatus, SourceType
from app.schemas.questions import QuestionOut

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
OptionalShort = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None


class QuizSummary(BaseModel):
    id: uuid.UUID
    title: str
    status: QuizStatus
    mode: str
    source_type: str
    topic: str | None
    subject: str | None
    question_count: int
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None


class SourceDocumentRef(BaseModel):
    id: uuid.UUID | None
    filename: str | None
    available: bool


class QuizDetail(QuizSummary):
    description: str | None
    audience: str | None
    settings: dict[str, Any]
    source_document: SourceDocumentRef | None
    questions: list[QuestionOut]
    total_marks: int
    attempt_count: int


class QuizCreate(BaseModel):
    """Manual (blank) quiz creation; questions are added in the editor."""

    model_config = ConfigDict(extra="forbid")

    title: Title
    description: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None
    ) = None
    topic: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    subject: OptionalShort = None
    audience: OptionalShort = None
    mode: QuizMode = QuizMode.NON_TECHNICAL


class QuizUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    description: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None
    ) = None
    topic: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    subject: OptionalShort = None
    audience: OptionalShort = None
    mode: QuizMode | None = None


class QuizListFilters(BaseModel):
    status: QuizStatus | None = None
    search: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    source_type: SourceType | None = None
