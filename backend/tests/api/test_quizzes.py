from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from tests.api.test_generation import generate

pytestmark = pytest.mark.db


def single_choice(prompt: str = "Which planet is closest to the sun?", **kw: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "question_type": "single_choice",
        "difficulty": "easy",
        "prompt": prompt,
        "options": [{"text": "Mercury"}, {"text": "Venus"}, {"text": "Mars"}],
        "correct_option_indexes": [0],
        "explanation": "Mercury orbits closest to the sun.",
    }
    body.update(kw)
    return body


async def manual_quiz(client: AsyncClient, title: str = "Astronomy basics") -> dict[str, Any]:
    response = await client.post("/api/v1/quizzes", json={"title": title})
    assert response.status_code == 201, response.text
    return dict(response.json())


async def test_manual_quiz_question_crud_and_publish(user_client: AsyncClient) -> None:
    quiz = await manual_quiz(user_client)
    qid = quiz["id"]
    assert quiz["status"] == "draft" and quiz["questions"] == []

    publish_empty = await user_client.post(f"/api/v1/quizzes/{qid}/publish")
    assert publish_empty.status_code == 409
    assert publish_empty.json()["error"]["code"] == "quiz_has_no_questions"

    q1 = (await user_client.post(f"/api/v1/quizzes/{qid}/questions", json=single_choice())).json()
    tf = {
        "question_type": "true_false",
        "difficulty": "medium",
        "prompt": "The sun is a star.",
        "correct_boolean": True,
        "explanation": "The sun is a G-type main-sequence star.",
    }
    q2 = await user_client.post(f"/api/v1/quizzes/{qid}/questions", json=tf)
    assert q2.status_code == 201 and q2.json()["position"] == 2
    assert q1["ai_generated"] is False
    assert len(q1["correct_option_ids"]) == 1
    assert q1["correct_option_ids"][0] == q1["options"][0]["id"]

    edited = await user_client.patch(
        f"/api/v1/quizzes/{qid}/questions/{q1['id']}",
        json=single_choice("Which planet is the largest?", correct_option_indexes=[1]),
    )
    assert edited.status_code == 200
    assert edited.json()["prompt"] == "Which planet is the largest?"
    assert edited.json()["correct_option_ids"] == [edited.json()["options"][1]["id"]]

    published = await user_client.post(f"/api/v1/quizzes/{qid}/publish")
    assert published.status_code == 200 and published.json()["status"] == "published"

    assert (
        await user_client.delete(f"/api/v1/quizzes/{qid}/questions/{q1['id']}")
    ).status_code == 204
    last = await user_client.delete(f"/api/v1/quizzes/{qid}/questions/{q2.json()['id']}")
    assert last.status_code == 409 and last.json()["error"]["code"] == "last_question"

    detail = (await user_client.get(f"/api/v1/quizzes/{qid}")).json()
    assert [q["position"] for q in detail["questions"]] == [1]

    unpublished = await user_client.post(f"/api/v1/quizzes/{qid}/unpublish")
    assert unpublished.json()["status"] == "draft"


@pytest.mark.parametrize(
    "overrides",
    [
        {"correct_option_indexes": [5]},
        {"correct_option_indexes": [0, 1]},
        {"options": [{"text": "A"}]},
        {"options": [{"text": "Same"}, {"text": "same"}]},
        {"prompt": "?"},
        {"marks": 0},
        {"question_type": "true_false"},
        {"variant": "code_output"},
        {"unexpected": "field"},
    ],
)
async def test_invalid_question_edits_rejected(
    user_client: AsyncClient, overrides: dict[str, Any]
) -> None:
    quiz = await manual_quiz(user_client)
    response = await user_client.post(
        f"/api/v1/quizzes/{quiz['id']}/questions", json=single_choice(**overrides)
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


async def test_update_list_search_duplicate_delete(user_client: AsyncClient) -> None:
    quiz = await manual_quiz(user_client)
    await user_client.post(f"/api/v1/quizzes/{quiz['id']}/questions", json=single_choice())
    await manual_quiz(user_client, "Roman history")

    patched = await user_client.patch(
        f"/api/v1/quizzes/{quiz['id']}", json={"title": "Planets 101", "subject": "Science"}
    )
    assert patched.json()["title"] == "Planets 101" and patched.json()["subject"] == "Science"

    search = (await user_client.get("/api/v1/quizzes", params={"search": "planets"})).json()
    assert [q["title"] for q in search["items"]] == ["Planets 101"]
    paged = (await user_client.get("/api/v1/quizzes", params={"page_size": 1})).json()
    assert paged["total"] == 2 and len(paged["items"]) == 1

    copy = await user_client.post(f"/api/v1/quizzes/{quiz['id']}/duplicate")
    assert copy.status_code == 201
    assert copy.json()["status"] == "draft"
    assert copy.json()["id"] != quiz["id"]
    assert len(copy.json()["questions"]) == 1

    assert (await user_client.delete(f"/api/v1/quizzes/{quiz['id']}")).status_code == 204
    assert (await user_client.get(f"/api/v1/quizzes/{quiz['id']}")).status_code == 404
    assert (await user_client.get("/api/v1/quizzes")).json()["total"] == 2


async def test_regenerate_question_with_stub(db_app: FastAPI, user_client: AsyncClient) -> None:
    job = await generate(db_app, user_client, question_count=5)
    quiz = (await user_client.get(f"/api/v1/quizzes/{job['quiz_id']}")).json()
    target = quiz["questions"][2]
    response = await user_client.post(
        f"/api/v1/quizzes/{quiz['id']}/questions/{target['id']}/regenerate"
    )
    assert response.status_code == 200, response.text
    new = response.json()
    assert new["id"] == target["id"] and new["position"] == target["position"]
    assert new["prompt"] != target["prompt"]
    assert new["difficulty"] == target["difficulty"]


async def test_cross_user_quiz_access_is_404(
    user_client: AsyncClient, other_client: AsyncClient
) -> None:
    quiz = await manual_quiz(user_client)
    q = (
        await user_client.post(f"/api/v1/quizzes/{quiz['id']}/questions", json=single_choice())
    ).json()
    base = f"/api/v1/quizzes/{quiz['id']}"
    attempts = [
        other_client.get(base),
        other_client.patch(base, json={"title": "pwned"}),
        other_client.delete(base),
        other_client.post(f"{base}/publish"),
        other_client.post(f"{base}/duplicate"),
        other_client.post(f"{base}/questions", json=single_choice()),
        other_client.patch(f"{base}/questions/{q['id']}", json=single_choice()),
        other_client.delete(f"{base}/questions/{q['id']}"),
        other_client.post(f"{base}/questions/{q['id']}/regenerate"),
    ]
    for request in attempts:
        assert (await request).status_code == 404
    assert (await user_client.get(base)).json()["title"] == "Astronomy basics"


async def test_question_from_other_quiz_is_404(user_client: AsyncClient) -> None:
    a = await manual_quiz(user_client, "A quiz")
    b = await manual_quiz(user_client, "B quiz")
    q = (
        await user_client.post(f"/api/v1/quizzes/{a['id']}/questions", json=single_choice())
    ).json()
    response = await user_client.patch(
        f"/api/v1/quizzes/{b['id']}/questions/{q['id']}", json=single_choice()
    )
    assert response.status_code == 404


async def test_csrf_required_for_mutations(db_app: FastAPI, user_client: AsyncClient) -> None:
    from httpx import ASGITransport
    from httpx import AsyncClient as Raw

    async with Raw(transport=ASGITransport(app=db_app), base_url="http://test") as raw:
        raw.cookies = user_client.cookies
        response = await raw.post("/api/v1/quizzes", json={"title": "No CSRF"})
    assert response.status_code == 403


async def test_changes_are_committed_before_the_response(
    db_app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed commit must surface as an error, never as a 200 for a change that was lost.

    Regression: with a request-scoped session dependency FastAPI committed *after* sending
    the response, so clients saw "published" and then read the old draft back.
    """
    from sqlalchemy.ext.asyncio import AsyncSession

    from tests.conftest import new_client, register

    async with new_client(db_app, raise_app_exceptions=False) as user_client:
        await register(user_client)
        quiz = await manual_quiz(user_client)
        qid = quiz["id"]
        await user_client.post(f"/api/v1/quizzes/{qid}/questions", json=single_choice())

        async def failing_commit(self: AsyncSession) -> None:
            raise RuntimeError("simulated commit failure")

        with monkeypatch.context() as patch:
            patch.setattr(AsyncSession, "commit", failing_commit)
            response = await user_client.post(f"/api/v1/quizzes/{qid}/publish")
        assert response.status_code == 500
        assert "simulated" not in response.text  # safe, generic error body

        # Nothing was published, and a follow-up read sees the committed state.
        current = await user_client.get(f"/api/v1/quizzes/{qid}")
        assert current.json()["status"] == "draft"
        published = await user_client.post(f"/api/v1/quizzes/{qid}/publish")
        assert published.status_code == 200
        after = await user_client.get(f"/api/v1/quizzes/{qid}")
        assert after.json()["status"] == "published"
