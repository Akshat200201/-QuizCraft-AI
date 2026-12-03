import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.domain.enums import (
    JobStatus,
    QuizMode,
    RequestedQuestionType,
    SourceType,
    Variant,
)

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]


def _blank_to_none(value: str | None) -> str | None:
    return value if value and value.strip() else None


class TechnicalOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    programming_language: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None
    ) = None
    framework: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    skill_level: Literal["beginner", "intermediate", "advanced"] | None = None


class DifficultyMix(BaseModel):
    """Percentages per level; must sum to 100 (FR-CREATE-06)."""

    model_config = ConfigDict(extra="forbid")

    easy: int = Field(default=0, ge=0, le=100)
    medium: int = Field(default=100, ge=0, le=100)
    hard: int = Field(default=0, ge=0, le=100)

    @model_validator(mode="after")
    def _sum_to_100(self) -> "DifficultyMix":
        if self.easy + self.medium + self.hard != 100:
            raise ValueError("Difficulty percentages must add up to 100.")
        return self


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_type: SourceType
    document_id: uuid.UUID | None = None
    title: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    topic: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    description: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None
    ) = None
    subject: ShortText | None = None
    audience: ShortText | None = None
    mode: QuizMode = QuizMode.AUTO
    technical: TechnicalOptions | None = None
    difficulty: DifficultyMix = Field(default_factory=DifficultyMix)
    question_count: int = Field(default=10, ge=1, le=100)
    question_types: list[RequestedQuestionType] = Field(min_length=1, max_length=5)
    focus_areas: list[Variant] = Field(default_factory=list, max_length=10)
    instructions: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None
    ) = None

    @model_validator(mode="after")
    def _validate(self) -> "GenerationRequest":
        self.title = _blank_to_none(self.title)
        self.topic = _blank_to_none(self.topic)
        self.description = _blank_to_none(self.description)
        self.instructions = _blank_to_none(self.instructions)
        if self.source_type is SourceType.TOPIC and not self.topic:
            raise ValueError("Enter a topic to generate questions about.")
        if self.source_type is SourceType.TOPIC and len(self.topic or "") < 2:
            raise ValueError("The topic is too short.")
        if self.source_type is SourceType.DOCUMENT and self.document_id is None:
            raise ValueError("Choose a document to generate questions from.")
        if len(set(self.question_types)) != len(self.question_types):
            raise ValueError("Each question type can only be selected once.")
        if len(set(self.focus_areas)) != len(self.focus_areas):
            raise ValueError("Each focus area can only be selected once.")
        if (
            Variant.PROGRAMMING_PROBLEM in self.focus_areas
            and RequestedQuestionType.SHORT_ANSWER not in self.question_types
        ):
            raise ValueError(
                "Programming problems need the 'Short answer' question type (manually reviewed)."
            )
        return self


class ModeDetectRequest(BaseModel):
    topic: Annotated[str, StringConstraints(max_length=500)] | None = None
    description: Annotated[str, StringConstraints(max_length=2000)] | None = None
    subject: Annotated[str, StringConstraints(max_length=120)] | None = None
    document_id: uuid.UUID | None = None


class ModeDetectResponse(BaseModel):
    mode: QuizMode
    confidence: float
    matched_terms: list[str]


class JobError(BaseModel):
    code: str
    message: str
    retryable: bool


class GenerationJobOut(BaseModel):
    id: uuid.UUID
    status: JobStatus
    source_type: SourceType
    quiz_id: uuid.UUID | None
    document_id: uuid.UUID | None
    questions_requested: int
    questions_generated: int | None
    warnings: list[str]
    error: JobError | None
    provider: str
    model_name: str
    prompt_version: str
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    latency_ms: int | None
