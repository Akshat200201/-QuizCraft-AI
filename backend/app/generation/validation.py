"""Semantic validation of model output (BRD §13).

Schema-valid JSON is not trusted: each question is checked for supported type,
answer references, option sanity, explanation presence, execution claims,
duplicates and citation validity before it can be persisted.
"""

import json
import re
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from app.domain.enums import AUTO_GRADED_TYPES, QuestionType, Variant
from app.domain.text import clean_text, is_near_duplicate
from app.generation.grounding import SectionData, verify_reference
from app.generation.output_schema import GeneratedQuestion, GeneratedQuizEnvelope
from app.schemas.questions import OptionInput, QuestionInput, SourceReference

# Phrases implying the model ran code — not allowed (BRD §13: no implied execution).
_EXECUTION_CLAIM = re.compile(
    r"\b(I|we)\s+(ran|executed|tested|compiled)\b|\bwhen (I|we) run\b|\bafter running it\b",
    re.IGNORECASE,
)


class MalformedOutputError(Exception):
    """The response was not parseable JSON of the expected envelope shape."""


@dataclass
class PreparedQuestion:
    data: QuestionInput
    source_reference: SourceReference | None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ValidationOutcome:
    accepted: list[PreparedQuestion]
    rejected: list[str]
    detected_mode: str | None
    quiz_title: str | None


def parse_envelope(text: str) -> GeneratedQuizEnvelope:
    candidate = text.strip()
    # Tolerate a fenced code block even though JSON mode should not produce one.
    if candidate.startswith("```"):
        candidate = candidate.strip("`")
        candidate = candidate.removeprefix("json").strip()
    try:
        raw = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise MalformedOutputError("invalid_json") from exc
    if not isinstance(raw, dict):
        raise MalformedOutputError("not_an_object")
    try:
        return GeneratedQuizEnvelope.model_validate(raw)
    except ValidationError as exc:
        raise MalformedOutputError("envelope_schema") from exc


def _first_error(exc: ValidationError) -> str:
    err = exc.errors()[0]
    loc = ".".join(str(p) for p in err.get("loc", ()))
    return f"{loc}: {err.get('msg', 'invalid')}" if loc else str(err.get("msg", "invalid"))


def convert_question(
    item: dict[str, Any],
    *,
    allowed_types: set[QuestionType],
    allowed_variants: set[Variant],
    sections_by_label: dict[str, SectionData],
) -> tuple[QuestionInput, SourceReference | None]:
    """Convert one raw model question to a validated QuestionInput or raise ValueError."""
    try:
        gq = GeneratedQuestion.model_validate(item)
    except ValidationError as exc:
        raise ValueError(f"schema: {_first_error(exc)}") from exc

    if gq.type not in allowed_types:
        raise ValueError(f"type '{gq.type.value}' was not requested")

    try:
        variant = Variant(gq.variant) if gq.variant else Variant.STANDARD
    except ValueError:
        variant = Variant.STANDARD
    if variant not in allowed_variants:
        variant = Variant.STANDARD

    options: list[OptionInput] = []
    correct_indexes: list[int] = []
    if gq.type in (QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_SELECT):
        ids = [o.id.strip().lower() for o in gq.options]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate option ids")
        index_by_id = {oid: i for i, oid in enumerate(ids)}
        options = [OptionInput(text=clean_text(o.text)) for o in gq.options]
        for cid in gq.correct_option_ids:
            key = cid.strip().lower()
            if key not in index_by_id:
                raise ValueError("answer references an option that does not exist")
            correct_indexes.append(index_by_id[key])

    for text in (gq.prompt, gq.explanation, gq.model_answer):
        if _EXECUTION_CLAIM.search(text):
            raise ValueError("claims code was executed")

    if gq.type in AUTO_GRADED_TYPES and not gq.explanation.strip():
        raise ValueError("missing explanation")

    try:
        data = QuestionInput(
            question_type=gq.type,
            variant=variant,
            difficulty=gq.difficulty,
            prompt=clean_text(gq.prompt),
            context=clean_text(gq.context) or None,
            code_language=gq.code_language.strip() or None,
            code_snippet=gq.code_snippet.rstrip() or None,
            options=options,
            correct_option_indexes=correct_indexes,
            correct_boolean=gq.correct_boolean if gq.type is QuestionType.TRUE_FALSE else None,
            model_answer=clean_text(gq.model_answer) or None,
            rubric=[clean_text(r) for r in gq.rubric if r.strip()][:10],
            explanation=clean_text(gq.explanation),
        )
    except ValidationError as exc:
        raise ValueError(_first_error(exc)) from exc

    reference: SourceReference | None = None
    if sections_by_label:
        source = gq.source
        reference = (
            verify_reference(source.section_id, source.supporting_excerpt, sections_by_label)
            if source
            else SourceReference(status="unavailable")
        )
    return data, reference


def validate_output(
    text: str,
    *,
    allowed_types: set[QuestionType],
    allowed_variants: set[Variant],
    sections: list[SectionData],
    existing_prompts: list[str],
    max_questions: int,
    metadata: dict[str, Any],
) -> ValidationOutcome:
    envelope = parse_envelope(text)
    sections_by_label = {s.label: s for s in sections}
    seen = list(existing_prompts)
    accepted: list[PreparedQuestion] = []
    rejected: list[str] = []

    for number, item in enumerate(envelope.questions, start=1):
        if len(accepted) >= max_questions:
            rejected.append(f"question {number}: more questions than requested")
            continue
        try:
            data, reference = convert_question(
                item,
                allowed_types=allowed_types,
                allowed_variants=allowed_variants,
                sections_by_label=sections_by_label,
            )
        except ValueError as exc:
            rejected.append(f"question {number}: {exc}")
            continue
        if is_near_duplicate(data.prompt, seen):
            rejected.append(f"question {number}: duplicate of another question")
            continue
        seen.append(data.prompt)
        accepted.append(PreparedQuestion(data, reference, dict(metadata)))

    mode = (
        envelope.detected_mode if envelope.detected_mode in ("technical", "non_technical") else None
    )
    return ValidationOutcome(accepted, rejected, mode, clean_text(envelope.quiz_title) or None)
