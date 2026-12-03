"""Question schemas shared by AI-output conversion and manual editing.

``QuestionInput`` is the single validated shape for creating/updating a question,
whatever its origin, so the same rules apply to AI output and user edits
(FR-REVIEW-02, BRD §13). Options are referenced by index on input; stored
answer keys reference option UUIDs.
"""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.domain.enums import CODE_VARIANTS, Difficulty, QuestionType, Variant
from app.domain.text import fingerprint

PromptText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=4000)]
OptionText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=6000)]
CodeText = Annotated[str, StringConstraints(max_length=8000)]

MIN_OPTIONS = 2
MAX_OPTIONS = 8
MAX_MARKS = 10


class OptionInput(BaseModel):
    text: OptionText


class SourceReference(BaseModel):
    """Verified pointer into the source document, or explicitly unavailable (FR-AI-10)."""

    status: Literal["verified", "unavailable"]
    section_index: int | None = None
    page: int | None = None
    heading: str | None = None
    excerpt: str | None = None


class QuestionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_type: QuestionType
    variant: Variant = Variant.STANDARD
    difficulty: Difficulty
    prompt: PromptText
    context: LongText | None = None
    code_language: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None
    ) = None
    code_snippet: CodeText | None = None
    options: list[OptionInput] = Field(default_factory=list, max_length=MAX_OPTIONS)
    correct_option_indexes: list[int] = Field(default_factory=list, max_length=MAX_OPTIONS)
    correct_boolean: bool | None = None
    model_answer: LongText | None = None
    rubric: list[
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    ] = Field(default_factory=list, max_length=10)
    explanation: LongText = ""
    marks: int = Field(default=1, ge=1, le=MAX_MARKS)

    @model_validator(mode="after")
    def _validate_shape(self) -> "QuestionInput":
        t = self.question_type
        if t in (QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_SELECT):
            if len(self.options) < MIN_OPTIONS:
                raise ValueError(f"Provide at least {MIN_OPTIONS} answer options.")
            texts = [fingerprint(o.text) for o in self.options]
            if len(set(texts)) != len(texts):
                raise ValueError("Answer options must be distinct.")
            indexes = self.correct_option_indexes
            if len(set(indexes)) != len(indexes):
                raise ValueError("Correct answers must not repeat.")
            if any(i < 0 or i >= len(self.options) for i in indexes):
                raise ValueError("A correct answer refers to an option that does not exist.")
            if t is QuestionType.SINGLE_CHOICE and len(indexes) != 1:
                raise ValueError("Single-choice questions need exactly one correct option.")
            if t is QuestionType.MULTIPLE_SELECT and len(indexes) < 1:
                raise ValueError("Multiple-select questions need at least one correct option.")
        else:
            if self.options or self.correct_option_indexes:
                raise ValueError(f"{t.value} questions do not have answer options.")
        if t is QuestionType.TRUE_FALSE and self.correct_boolean is None:
            raise ValueError("True/False questions need a correct answer (true or false).")
        if t is QuestionType.SHORT_ANSWER and not (self.model_answer or "").strip():
            raise ValueError("Short-answer questions need a model answer for review.")
        if self.variant in CODE_VARIANTS and not (self.code_snippet or "").strip():
            raise ValueError("Code questions must include a code snippet.")
        if self.code_snippet is not None and not self.code_snippet.strip():
            self.code_snippet = None
        return self


class OptionOut(BaseModel):
    id: uuid.UUID
    text: str


class QuestionOut(BaseModel):
    """Owner/editor view: includes the answer key. Never used for quiz-taking."""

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
    correct_option_ids: list[uuid.UUID]
    correct_boolean: bool | None
    model_answer: str | None
    rubric: list[str]
    explanation: str
    marks: int
    source_reference: SourceReference | None
    ai_generated: bool
    updated_at: datetime


def answer_key_for(data: QuestionInput, option_ids: list[uuid.UUID]) -> dict[str, Any]:
    """Build the stored answer key (authoritative for grading)."""
    t = data.question_type
    if t in (QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_SELECT):
        return {"option_ids": [str(option_ids[i]) for i in sorted(data.correct_option_indexes)]}
    if t is QuestionType.TRUE_FALSE:
        return {"value": bool(data.correct_boolean)}
    return {"model_answer": data.model_answer or "", "rubric": data.rubric}
