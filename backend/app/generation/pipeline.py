"""Provider calls with bounded retries, validation and a single top-up round.

Pure orchestration (no database): given a provider and a prompt input, return
validated questions or raise ``GenerationError`` with a safe, stable code.
"""

import asyncio
import functools
import logging
import random
from collections.abc import Callable
from dataclasses import dataclass, field

from app.core.config import Settings
from app.domain.enums import Variant
from app.generation.output_schema import RESPONSE_JSON_SCHEMA
from app.generation.prompts import SYSTEM_INSTRUCTION_V1, PromptInput, build_user_content
from app.generation.validation import (
    MalformedOutputError,
    PreparedQuestion,
    ValidationOutcome,
    validate_output,
)
from app.integrations.llm import LLMError, LLMProvider, LLMRequest, LLMResponse

logger = logging.getLogger(__name__)

MAX_ROUNDS = 2  # initial generation + one top-up for missing/rejected questions


class GenerationError(Exception):
    def __init__(self, code: str, safe_message: str, retryable: bool) -> None:
        self.code = code
        self.safe_message = safe_message
        self.retryable = retryable
        super().__init__(code)


@dataclass
class PipelineResult:
    questions: list[PreparedQuestion]
    quiz_title: str | None
    detected_mode: str | None
    warnings: list[str] = field(default_factory=list)
    provider_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""


@dataclass
class _CallStats:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""


async def _call_validated(
    provider: LLMProvider,
    request: LLMRequest,
    settings: Settings,
    stats: _CallStats,
    validate: Callable[[str], ValidationOutcome],
) -> ValidationOutcome:
    """Call the provider, retrying transient failures and malformed output (bounded)."""
    attempts = settings.gemini_max_retries + 1
    last_error: Exception | None = None
    for attempt in range(attempts):
        if attempt:
            delay = settings.gemini_retry_base_delay_seconds * (2 ** (attempt - 1))
            await asyncio.sleep(delay + random.uniform(0, delay / 2))  # noqa: S311 - jitter
        stats.calls += 1
        try:
            response: LLMResponse = await provider.generate(request)
        except LLMError as exc:
            logger.warning(
                "llm_call_failed",
                extra={"code": exc.code, "retryable": exc.retryable, "attempt": attempt + 1},
            )
            if not exc.retryable:
                raise
            last_error = exc
            continue
        stats.input_tokens += response.input_tokens or 0
        stats.output_tokens += response.output_tokens or 0
        stats.model = response.model
        try:
            return validate(response.text)
        except MalformedOutputError as exc:
            logger.warning(
                "llm_malformed_output", extra={"reason": str(exc), "attempt": attempt + 1}
            )
            last_error = exc

    if isinstance(last_error, LLMError):
        raise last_error
    raise GenerationError(
        "invalid_ai_output",
        "The AI returned a response we could not use. Please try again.",
        retryable=True,
    )


async def run_pipeline(
    provider: LLMProvider,
    prompt: PromptInput,
    settings: Settings,
    *,
    existing_prompts: list[str] | None = None,
    metadata: dict[str, object] | None = None,
) -> PipelineResult:
    allowed_types = {s.question_type for s in prompt.slots}
    allowed_variants = {Variant(v) for v in prompt.allowed_variants} | {
        Variant.STANDARD,
        Variant.SCENARIO,
    }
    requested = len(prompt.slots)
    accepted: list[PreparedQuestion] = []
    warnings: list[str] = []
    stats = _CallStats()
    title: str | None = None
    detected: str | None = None
    avoid = list(existing_prompts or [])
    remaining_slots = list(prompt.slots)

    for round_number in range(MAX_ROUNDS):
        round_prompt = PromptInput(
            **{**prompt.__dict__, "slots": remaining_slots, "avoid_prompts": avoid}
        )
        request = LLMRequest(
            system_instruction=SYSTEM_INSTRUCTION_V1,
            user_content=build_user_content(round_prompt),
            response_schema=RESPONSE_JSON_SCHEMA,
            temperature=settings.gemini_temperature,
            max_output_tokens=settings.gemini_max_output_tokens,
            timeout_seconds=settings.gemini_timeout_seconds,
        )
        validate = functools.partial(
            validate_output,
            allowed_types=allowed_types,
            allowed_variants=allowed_variants,
            sections=prompt.sections,
            existing_prompts=avoid,
            max_questions=len(remaining_slots),
            metadata={**(metadata or {}), "round": round_number + 1},
        )
        outcome = await _call_validated(provider, request, settings, stats, validate)
        title = title or outcome.quiz_title
        detected = detected or outcome.detected_mode
        accepted.extend(outcome.accepted)
        avoid.extend(q.data.prompt for q in outcome.accepted)
        if outcome.rejected:
            logger.info(
                "generation_questions_rejected",
                extra={"count": len(outcome.rejected), "reasons": outcome.rejected[:10]},
            )
        missing = requested - len(accepted)
        if missing <= 0:
            break
        remaining_slots = [
            type(s)(i + 1, s.question_type, s.difficulty, s.variant_hint)
            for i, s in enumerate(prompt.slots[-missing:])
        ]

    if not accepted:
        raise GenerationError(
            "invalid_ai_output",
            "The AI could not produce valid questions for this request. "
            "Try again, or adjust the topic or settings.",
            retryable=True,
        )
    if len(accepted) < requested:
        warnings.append(
            f"Generated {len(accepted)} of {requested} requested questions; some AI output "
            "did not pass quality checks."
        )
    if prompt.sections:
        unverified = sum(
            1 for q in accepted if q.source_reference and q.source_reference.status != "verified"
        )
        if unverified:
            warnings.append(
                f"{unverified} question(s) have no verified source reference. "
                "Review them against your document."
            )

    for i, q in enumerate(accepted):
        q.metadata.setdefault("slot", i + 1)
    return PipelineResult(
        questions=accepted[:requested],
        quiz_title=title,
        detected_mode=detected,
        warnings=warnings,
        provider_calls=stats.calls,
        input_tokens=stats.input_tokens,
        output_tokens=stats.output_tokens,
        model=stats.model,
    )
