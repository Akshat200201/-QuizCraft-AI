"""Versioned contract for the model's JSON output (BRD §13).

The JSON schema sent to the provider is deliberately simple (no nullable unions,
no $refs) so it works across structured-output implementations: "not applicable"
values are empty strings/arrays. Every response is still validated independently.
"""

from typing import Any

from pydantic import BaseModel, Field

from app.domain.enums import Difficulty, QuestionType, Variant

SCHEMA_VERSION = "quiz-output-v1"


class GeneratedOption(BaseModel):
    id: str = Field(max_length=8)
    text: str = Field(max_length=2000)


class GeneratedSource(BaseModel):
    section_id: str = Field(default="", max_length=16)
    supporting_excerpt: str = Field(default="", max_length=2000)


class GeneratedQuestion(BaseModel):
    """Lenient parse of one question; strict rules are applied in validation.py."""

    number: int | None = None
    type: QuestionType
    variant: str = ""
    difficulty: Difficulty
    prompt: str = Field(max_length=8000)
    context: str = Field(default="", max_length=12000)
    code_language: str = Field(default="", max_length=60)
    code_snippet: str = Field(default="", max_length=12000)
    options: list[GeneratedOption] = Field(default_factory=list, max_length=12)
    correct_option_ids: list[str] = Field(default_factory=list, max_length=12)
    correct_boolean: bool | None = None
    model_answer: str = Field(default="", max_length=8000)
    rubric: list[str] = Field(default_factory=list, max_length=12)
    explanation: str = Field(default="", max_length=8000)
    source: GeneratedSource | None = None


class GeneratedQuizEnvelope(BaseModel):
    """Top level is parsed first; questions are validated one by one so a single
    bad question does not discard the whole response."""

    detected_mode: str = ""
    quiz_title: str = Field(default="", max_length=400)
    questions: list[dict[str, Any]] = Field(default_factory=list, max_length=200)


def _str(max_hint: str = "") -> dict[str, Any]:
    schema: dict[str, Any] = {"type": "string"}
    if max_hint:
        schema["description"] = max_hint
    return schema


RESPONSE_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "detected_mode": {"type": "string", "enum": ["technical", "non_technical"]},
        "quiz_title": _str("Short, descriptive quiz title (max 120 characters)."),
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "number": {"type": "integer"},
                    "type": {"type": "string", "enum": [t.value for t in QuestionType]},
                    "variant": {"type": "string", "enum": [v.value for v in Variant]},
                    "difficulty": {"type": "string", "enum": [d.value for d in Difficulty]},
                    "prompt": _str("The question text."),
                    "context": _str("Scenario or passage the question depends on, or empty."),
                    "code_language": _str("Language of code_snippet, or empty."),
                    "code_snippet": _str("Self-contained code/SQL for code questions, or empty."),
                    "options": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"id": {"type": "string"}, "text": {"type": "string"}},
                            "required": ["id", "text"],
                        },
                    },
                    "correct_option_ids": {"type": "array", "items": {"type": "string"}},
                    "correct_boolean": {"type": "boolean"},
                    "model_answer": _str("Reference answer for short_answer, else empty."),
                    "rubric": {"type": "array", "items": {"type": "string"}},
                    "explanation": _str("Why the correct answer is correct."),
                    "source": {
                        "type": "object",
                        "properties": {
                            "section_id": _str("e.g. S3, or empty if not document-based."),
                            "supporting_excerpt": _str("Verbatim quote from that section."),
                        },
                        "required": ["section_id", "supporting_excerpt"],
                    },
                },
                "required": [
                    "number",
                    "type",
                    "variant",
                    "difficulty",
                    "prompt",
                    "context",
                    "code_language",
                    "code_snippet",
                    "options",
                    "correct_option_ids",
                    "correct_boolean",
                    "model_answer",
                    "rubric",
                    "explanation",
                    "source",
                ],
            },
        },
    },
    "required": ["detected_mode", "quiz_title", "questions"],
}
