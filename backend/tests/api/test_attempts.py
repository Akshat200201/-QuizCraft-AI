from typing import Any

import pytest
from httpx import AsyncClient, Response

from tests.api.test_quizzes import manual_quiz, single_choice

pytestmark = pytest.mark.db


async def published_quiz(client: AsyncClient) -> dict[str, Any]:
    quiz = await manual_quiz(client, "Solar system")
    base = f"/api/v1/quizzes/{quiz['id']}/questions"
    await client.post(base, json=single_choice(marks=2))
    await client.post(
        base,
        json={
            "question_type": "multiple_select",
            "difficulty": "medium",
            "prompt": "Which of these are gas giants?",
            "options": [{"text": "Jupiter"}, {"text": "Mars"}, {"text": "Saturn"}],
            "correct_option_indexes": [0, 2],
            "explanation": "Jupiter and Saturn are gas giants.",
        },
    )
    await client.post(
        base,
        json={
            "question_type": "true_false",
            "difficulty": "hard",
            "prompt": "Pluto is classified as a major planet.",
            "correct_boolean": False,
            "explanation": "Pluto was reclassified as a dwarf planet in 2006.",
        },
    )
    await client.post(
        base,
        json={
            "question_type": "short_answer",
            "difficulty": "medium",
            "prompt": "Explain why Venus is hotter than Mercury.",
            "model_answer": "Its thick CO2 atmosphere causes a runaway greenhouse effect.",
            "rubric": ["Mentions atmosphere", "Mentions greenhouse effect"],
            "explanation": "Greenhouse effect.",
        },
    )
    published = await client.post(f"/api/v1/quizzes/{quiz['id']}/publish")
    assert published.status_code == 200, published.text
    return dict(published.json())


def _no_answer_keys(payload: Any) -> None:
    text = str(payload)
    for forbidden in (
        "correct_option_ids",
        "correct_boolean",
        "model_answer",
        "answer_key",
        "explanation",
        "rubric",
        "Greenhouse",
    ):
        assert forbidden not in text, forbidden


async def test_full_attempt_flow(user_client: AsyncClient) -> None:
    quiz = await published_quiz(user_client)
    owner_view = {q["position"]: q for q in quiz["questions"]}

    start = await user_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts")
    assert start.status_code == 201
    attempt = start.json()
    _no_answer_keys(attempt)
    assert attempt["status"] == "in_progress" and attempt["question_count"] == 4
    aid = attempt["id"]
    qs = {q["position"]: q for q in attempt["questions"]}

    # Resuming returns the same attempt.
    again = await user_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts")
    assert again.status_code == 200 and again.json()["id"] == aid

    async def put(pos: int, body: dict[str, Any]) -> Response:
        return await user_client.put(f"/api/v1/attempts/{aid}/answers/{qs[pos]['id']}", json=body)

    correct_single = owner_view[1]["correct_option_ids"][0]
    assert (await put(1, {"option_ids": [correct_single]})).status_code == 200
    # Multiple select: only one of the two correct options -> incorrect (all-or-nothing).
    assert (
        await put(2, {"option_ids": [owner_view[2]["correct_option_ids"][0]]})
    ).status_code == 200
    assert (await put(4, {"text": "Thick atmosphere"})).status_code == 200
    # Change answer then clear it: question 3 ends unanswered.
    assert (await put(3, {"value": True})).status_code == 200
    assert (await put(3, {})).json() is None

    detail = (await user_client.get(f"/api/v1/attempts/{aid}")).json()
    _no_answer_keys(detail)
    assert detail["answered_count"] == 3
    assert (await user_client.get(f"/api/v1/attempts/{aid}/result")).status_code == 409

    # Editing the quiz after starting does not change the attempt's snapshot.
    await user_client.patch(
        f"/api/v1/quizzes/{quiz['id']}/questions/{owner_view[1]['id']}",
        json=single_choice("Edited prompt after start?", correct_option_indexes=[2]),
    )

    result = (await user_client.post(f"/api/v1/attempts/{aid}/submit")).json()
    assert result["status"] == "needs_review"
    assert result["score"] == 2 and result["max_score"] == 4 and result["percentage"] == 50
    assert (result["correct_count"], result["incorrect_count"]) == (1, 1)
    assert (result["unanswered_count"], result["pending_review_count"]) == (1, 1)
    outcomes = {q["position"]: q["outcome"] for q in result["questions"]}
    assert outcomes == {1: "correct", 2: "incorrect", 3: "unanswered", 4: "pending_review"}
    by_q = {q["position"]: q for q in result["questions"]}
    assert by_q[1]["prompt"] == "Which planet is closest to the sun?"
    assert by_q[3]["correct_boolean"] is False and by_q[3]["explanation"]
    assert by_q[4]["model_answer"] and by_q[4]["marks_awarded"] is None
    assert [r["key"] for r in result["by_difficulty"]] == ["easy", "medium", "hard"]

    # Submit is idempotent; answers are locked afterwards.
    second = (await user_client.post(f"/api/v1/attempts/{aid}/submit")).json()
    assert second["submitted_at"] == result["submitted_at"]
    locked = await put(1, {"option_ids": [correct_single]})
    assert locked.status_code == 409 and locked.json()["error"]["code"] == "attempt_submitted"

    history = (await user_client.get("/api/v1/attempts")).json()
    assert history["total"] == 1 and history["items"][0]["percentage"] == 50

    # A new attempt can start after submission; the quiz now archives on delete.
    assert (await user_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts")).status_code == 201
    assert (await user_client.delete(f"/api/v1/quizzes/{quiz['id']}")).status_code == 204
    assert (await user_client.get(f"/api/v1/attempts/{aid}/result")).status_code == 200


async def test_invalid_answers_rejected(user_client: AsyncClient) -> None:
    quiz = await published_quiz(user_client)
    attempt = (await user_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts")).json()
    qs = {q["position"]: q for q in attempt["questions"]}
    aid = attempt["id"]
    other_quiz_option = quiz["questions"][1]["options"][0]["id"]
    cases = [
        (1, {"option_ids": [other_quiz_option]}),
        (1, {"option_ids": [o["id"] for o in qs[1]["options"][:2]]}),
        (1, {"value": True}),
        (3, {"option_ids": [qs[1]["options"][0]["id"]]}),
        (4, {"value": False}),
    ]
    for pos, body in cases:
        response = await user_client.put(
            f"/api/v1/attempts/{aid}/answers/{qs[pos]['id']}", json=body
        )
        assert response.status_code == 422, (pos, body, response.text)
    missing = await user_client.put(
        f"/api/v1/attempts/{aid}/answers/{quiz['id']}", json={"value": True}
    )
    assert missing.status_code == 404


async def test_draft_quiz_cannot_be_attempted(user_client: AsyncClient) -> None:
    quiz = await manual_quiz(user_client)
    response = await user_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "quiz_not_published"


async def test_attempts_are_private(user_client: AsyncClient, other_client: AsyncClient) -> None:
    quiz = await published_quiz(user_client)
    attempt = (await user_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts")).json()
    aid, qid = attempt["id"], attempt["questions"][0]["id"]
    for response in [
        await other_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts"),
        await other_client.get(f"/api/v1/attempts/{aid}"),
        await other_client.put(f"/api/v1/attempts/{aid}/answers/{qid}", json={"value": True}),
        await other_client.post(f"/api/v1/attempts/{aid}/submit"),
        await other_client.get(f"/api/v1/attempts/{aid}/result"),
        await other_client.get(f"/api/v1/quizzes/{quiz['id']}/analytics"),
    ]:
        assert response.status_code == 404
    assert (await other_client.get("/api/v1/attempts")).json()["total"] == 0
    assert (await user_client.get(f"/api/v1/attempts/{aid}")).json()["status"] == "in_progress"


async def test_dashboard_and_quiz_analytics(user_client: AsyncClient) -> None:
    empty = (await user_client.get("/api/v1/dashboard/summary")).json()
    assert empty["quizzes_total"] == 0 and empty["average_percentage"] is None

    quiz = await published_quiz(user_client)
    await manual_quiz(user_client, "Draft quiz")
    owner = {q["position"]: q for q in quiz["questions"]}
    for picks in ([owner[1]["correct_option_ids"][0]], [owner[1]["options"][1]["id"]]):
        attempt = (await user_client.post(f"/api/v1/quizzes/{quiz['id']}/attempts")).json()
        first = attempt["questions"][0]["id"]
        await user_client.put(
            f"/api/v1/attempts/{attempt['id']}/answers/{first}", json={"option_ids": picks}
        )
        await user_client.put(
            f"/api/v1/attempts/{attempt['id']}/answers/{attempt['questions'][2]['id']}",
            json={"value": False},
        )
        await user_client.post(f"/api/v1/attempts/{attempt['id']}/submit")

    summary = (await user_client.get("/api/v1/dashboard/summary")).json()
    assert summary["quizzes_total"] == 2
    assert (summary["quizzes_draft"], summary["quizzes_published"]) == (1, 1)
    assert summary["attempts_submitted"] == 2
    # Attempt 1: 2 + 0 + 1 of 4 = 75%; attempt 2: 0 + 0 + 1 of 4 = 25%.
    assert summary["average_percentage"] == 50
    assert summary["best_percentage"] == 75
    assert [p["percentage"] for p in summary["trend"]] == [75, 25]
    assert len(summary["recent_attempts"]) == 2

    analytics = (await user_client.get(f"/api/v1/quizzes/{quiz['id']}/analytics")).json()
    assert analytics["attempts_submitted"] == 2
    assert analytics["latest_percentage"] == 25
    rates = {q["position"]: q["correct_rate"] for q in analytics["questions"]}
    assert rates == {1: 50.0, 2: 0.0, 3: 100.0, 4: None}
    assert {d["difficulty"] for d in analytics["by_difficulty"]} == {"easy", "medium", "hard"}
