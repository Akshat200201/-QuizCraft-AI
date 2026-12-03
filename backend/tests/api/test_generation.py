import asyncio
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.integrations.llm import LLMRateLimitError, LLMRequest, LLMResponse
from tests.conftest import AppFactory, new_client, register
from tests.fakes import ScriptedProvider

pytestmark = pytest.mark.db


def topic_request(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "source_type": "topic",
        "topic": "Python list comprehensions",
        "mode": "technical",
        "difficulty": {"easy": 40, "medium": 40, "hard": 20},
        "question_count": 6,
        "question_types": ["single_choice", "true_false", "multiple_select"],
    }
    body.update(overrides)
    return body


async def generate(app: FastAPI, client: AsyncClient, **overrides: Any) -> dict[str, Any]:
    response = await client.post("/api/v1/quiz-generations", json=topic_request(**overrides))
    assert response.status_code == 202, response.text
    await app.state.ctx.runner.drain()
    job = (await client.get(f"/api/v1/quiz-generations/{response.json()['id']}")).json()
    return dict(job)


async def test_topic_generation_end_to_end(db_app: FastAPI, user_client: AsyncClient) -> None:
    job = await generate(db_app, user_client)
    assert job["status"] == "completed", job
    assert job["questions_generated"] == 6
    assert job["provider"] == "stub" and job["prompt_version"] == "quiz-gen-v1"

    quiz = (await user_client.get(f"/api/v1/quizzes/{job['quiz_id']}")).json()
    assert quiz["status"] == "draft"
    assert quiz["mode"] == "technical"
    assert len(quiz["questions"]) == 6
    difficulties = [q["difficulty"] for q in quiz["questions"]]
    assert difficulties.count("hard") == 1 or difficulties.count("hard") == 2
    assert {q["question_type"] for q in quiz["questions"]} == {
        "single_choice",
        "true_false",
        "multiple_select",
    }
    assert all(q["ai_generated"] for q in quiz["questions"])
    # Owner view includes answer keys for review.
    assert any(q["correct_option_ids"] for q in quiz["questions"])

    listing = (await user_client.get("/api/v1/quizzes")).json()
    assert listing["total"] == 1 and listing["items"][0]["question_count"] == 6


async def test_idempotency_key_returns_same_job(db_app: FastAPI, user_client: AsyncClient) -> None:
    headers = {"Idempotency-Key": "submit-123"}
    first = await user_client.post(
        "/api/v1/quiz-generations", json=topic_request(), headers=headers
    )
    second = await user_client.post(
        "/api/v1/quiz-generations", json=topic_request(), headers=headers
    )
    assert first.status_code == 202 and second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    await db_app.state.ctx.runner.drain()


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"question_count": 50}, "invalid_question_count"),
        ({"mode": "non_technical", "focus_areas": ["code_output"]}, "incompatible_settings"),
        ({"focus_areas": ["reading_comprehension"]}, "incompatible_settings"),
    ],
)
async def test_incompatible_settings_rejected(
    user_client: AsyncClient, overrides: dict[str, Any], code: str
) -> None:
    response = await user_client.post("/api/v1/quiz-generations", json=topic_request(**overrides))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code


@pytest.mark.parametrize(
    "overrides",
    [
        {"topic": ""},
        {"question_types": []},
        {"difficulty": {"easy": 50, "medium": 10, "hard": 10}},
        {"focus_areas": ["programming_problem"]},
        {"source_type": "document"},
    ],
)
async def test_request_validation(user_client: AsyncClient, overrides: dict[str, Any]) -> None:
    response = await user_client.post("/api/v1/quiz-generations", json=topic_request(**overrides))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


async def test_auto_mode_detection(db_app: FastAPI, user_client: AsyncClient) -> None:
    detect = await user_client.post(
        "/api/v1/quiz-generations/detect-mode", json={"topic": "Kubernetes networking"}
    )
    assert detect.json()["mode"] == "technical"
    job = await generate(db_app, user_client, mode="auto", topic="The history of jazz")
    quiz = (await user_client.get(f"/api/v1/quizzes/{job['quiz_id']}")).json()
    assert quiz["mode"] == "non_technical"


async def test_provider_failure_is_safe_and_retryable(
    db_app: FastAPI, user_client: AsyncClient
) -> None:
    db_app.state.ctx.provider_override = ScriptedProvider(LLMRateLimitError("quota detail secret"))
    job = await generate(db_app, user_client)
    assert job["status"] == "failed"
    assert job["error"]["code"] == "provider_rate_limited"
    assert job["error"]["retryable"] is True
    assert "secret" not in str(job)

    db_app.state.ctx.provider_override = None  # stub works again
    retry = await user_client.post(f"/api/v1/quiz-generations/{job['id']}/retry")
    assert retry.status_code == 202
    await db_app.state.ctx.runner.drain()
    again = (await user_client.get(f"/api/v1/quiz-generations/{job['id']}")).json()
    assert again["status"] == "completed" and again["quiz_id"]


async def test_missing_api_key_fails_job_safely(app_factory: AppFactory) -> None:
    app = await app_factory(ai_provider="gemini", gemini_api_key="")
    async with new_client(app) as client:
        await register(client)
        job = await generate(app, client)
    assert job["status"] == "failed"
    assert job["error"]["code"] == "provider_not_configured"


async def test_other_users_cannot_access_jobs_or_quizzes(
    db_app: FastAPI, user_client: AsyncClient, other_client: AsyncClient
) -> None:
    job = await generate(db_app, user_client)
    assert (await other_client.get(f"/api/v1/quiz-generations/{job['id']}")).status_code == 404
    assert (
        await other_client.post(f"/api/v1/quiz-generations/{job['id']}/retry")
    ).status_code == 404
    assert (await other_client.get(f"/api/v1/quizzes/{job['quiz_id']}")).status_code == 404
    assert (await other_client.get("/api/v1/quizzes")).json()["total"] == 0


class BlockingProvider:
    name = "blocking"
    model = "blocking-model"

    def __init__(self) -> None:
        self.release = asyncio.Event()

    async def generate(self, request: LLMRequest) -> LLMResponse:
        await self.release.wait()
        raise LLMRateLimitError()


async def test_active_job_limit(app_factory: AppFactory) -> None:
    app = await app_factory(generation_max_active_jobs_per_user=1)
    blocker = BlockingProvider()
    app.state.ctx.provider_override = blocker
    async with new_client(app) as client:
        await register(client)
        first = await client.post("/api/v1/quiz-generations", json=topic_request())
        second = await client.post("/api/v1/quiz-generations", json=topic_request())
        assert first.status_code == 202
        assert second.status_code == 429
        assert second.json()["error"]["code"] == "too_many_active_jobs"
        blocker.release.set()
        await app.state.ctx.runner.drain()
