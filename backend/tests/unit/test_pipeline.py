import json

import pytest

from app.core.config import Settings
from app.domain.enums import Difficulty, RequestedQuestionType
from app.domain.planning import build_plan
from app.generation.pipeline import GenerationError, run_pipeline
from app.generation.prompts import PromptInput
from app.integrations.gemini.client import map_api_error
from app.integrations.llm import (
    LLMAuthError,
    LLMRateLimitError,
    LLMRequest,
    LLMTimeoutError,
    LLMUnavailableError,
)
from tests.fakes import ScriptedProvider, envelope, mcq

SETTINGS = Settings(_env_file=None, gemini_retry_base_delay_seconds=0, gemini_max_retries=2)


def prompt(count: int = 3) -> PromptInput:
    return PromptInput(
        mode="non_technical",
        slots=build_plan(count, {Difficulty.MEDIUM: 100}, [RequestedQuestionType.SINGLE_CHOICE]),
        allowed_variants=["knowledge_check"],
        topic="Geography",
        description=None,
        subject=None,
        audience=None,
        instructions=None,
    )


def questions(*prompts: str) -> str:
    return envelope([mcq(i + 1, p, difficulty="medium") for i, p in enumerate(prompts)])


THREE = questions(
    "Which is the longest river?", "Which desert is the largest?", "Which mountain is tallest?"
)


async def test_success_first_call() -> None:
    provider = ScriptedProvider(THREE)
    result = await run_pipeline(provider, prompt(), SETTINGS)
    assert len(result.questions) == 3
    assert result.provider_calls == 1
    assert result.warnings == []
    assert provider.requests[0].response_schema["required"] == [
        "detected_mode",
        "quiz_title",
        "questions",
    ]


async def test_transient_errors_are_retried_with_bound() -> None:
    provider = ScriptedProvider(LLMRateLimitError(), LLMTimeoutError(), THREE)
    result = await run_pipeline(provider, prompt(), SETTINGS)
    assert result.provider_calls == 3

    always_down = ScriptedProvider(LLMUnavailableError())
    with pytest.raises(LLMUnavailableError):
        await run_pipeline(always_down, prompt(), SETTINGS)
    assert len(always_down.requests) == SETTINGS.gemini_max_retries + 1


async def test_non_transient_error_not_retried() -> None:
    provider = ScriptedProvider(LLMAuthError())
    with pytest.raises(LLMAuthError):
        await run_pipeline(provider, prompt(), SETTINGS)
    assert len(provider.requests) == 1


async def test_malformed_output_retried_then_fails_cleanly() -> None:
    provider = ScriptedProvider("{not json", THREE)
    assert len((await run_pipeline(provider, prompt(), SETTINGS)).questions) == 3

    garbage = ScriptedProvider("nonsense")
    with pytest.raises(GenerationError) as exc:
        await run_pipeline(garbage, prompt(), SETTINGS)
    assert exc.value.code == "invalid_ai_output" and exc.value.retryable


async def test_top_up_round_fills_missing_questions() -> None:
    def second(request: LLMRequest) -> str:
        plan = json.loads(
            request.user_content.split("<generation_plan>")[1].split("</generation_plan>")[0]
        )
        assert plan["question_count"] == 1
        assert "Which is the longest river?" in plan["avoid_prompts"]
        return questions("Which ocean is the deepest?")

    provider = ScriptedProvider(
        questions("Which is the longest river?", "Which desert is the largest?"), second
    )
    result = await run_pipeline(provider, prompt(), SETTINGS)
    assert len(result.questions) == 3
    assert result.provider_calls == 2


async def test_fewer_questions_produces_warning() -> None:
    provider = ScriptedProvider(questions("Which is the longest river?"))
    result = await run_pipeline(provider, prompt(), SETTINGS)
    assert len(result.questions) == 1
    assert "Generated 1 of 3" in result.warnings[0]


async def test_all_invalid_raises() -> None:
    provider = ScriptedProvider(envelope([mcq(1, "Bad answer ref question here?", correct="z")]))
    with pytest.raises(GenerationError):
        await run_pipeline(provider, prompt(1), SETTINGS)


def test_gemini_error_mapping() -> None:
    from google.genai import errors

    def err(code: int) -> errors.APIError:
        return errors.APIError(code, {"error": {"message": "x", "status": "X"}})

    assert isinstance(map_api_error(err(429)), LLMRateLimitError)
    assert isinstance(map_api_error(err(503)), LLMUnavailableError)
    assert isinstance(map_api_error(err(403)), LLMAuthError)
    assert not map_api_error(err(400)).retryable
