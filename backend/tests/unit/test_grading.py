from typing import Any

from app.domain.grading import grade_attempt, grade_question


def q(
    qid: str, qtype: str, key: dict[str, Any], difficulty: str = "easy", marks: int = 1
) -> dict[str, Any]:
    return {
        "id": qid,
        "question_type": qtype,
        "difficulty": difficulty,
        "marks": marks,
        "answer_key": key,
    }


SINGLE = q("1", "single_choice", {"option_ids": ["a"]}, marks=2)
MULTI = q("2", "multiple_select", {"option_ids": ["a", "c"]}, "medium")
TF = q("3", "true_false", {"value": False}, "hard")
SHORT = q("4", "short_answer", {"model_answer": "x", "rubric": []}, "medium", marks=5)


def test_single_choice() -> None:
    assert grade_question(SINGLE, {"option_ids": ["a"]}).marks_awarded == 2
    wrong = grade_question(SINGLE, {"option_ids": ["b"]})
    assert wrong.outcome == "incorrect" and wrong.marks_awarded == 0


def test_multiple_select_is_all_or_nothing() -> None:
    assert grade_question(MULTI, {"option_ids": ["c", "a"]}).is_correct is True
    assert grade_question(MULTI, {"option_ids": ["a"]}).is_correct is False
    assert grade_question(MULTI, {"option_ids": ["a", "b", "c"]}).is_correct is False


def test_true_false_requires_boolean_identity() -> None:
    assert grade_question(TF, {"value": False}).is_correct is True
    assert grade_question(TF, {"value": True}).is_correct is False
    assert grade_question(TF, {"value": 0}).outcome == "unanswered"


def test_unanswered_and_short_answer() -> None:
    assert grade_question(SINGLE, None).outcome == "unanswered"
    assert grade_question(SINGLE, {"option_ids": []}).outcome == "unanswered"
    pending = grade_question(SHORT, {"text": "my answer"})
    assert pending.outcome == "pending_review"
    assert pending.marks_awarded is None and not pending.counts_toward_score
    assert grade_question(SHORT, {"text": "  "}).outcome == "unanswered"


def test_attempt_totals_exclude_short_answer() -> None:
    report = grade_attempt(
        [SINGLE, MULTI, TF, SHORT],
        {"1": {"option_ids": ["a"]}, "2": {"option_ids": ["a"]}, "4": {"text": "essay"}},
    )
    overall = report.overall
    assert (overall.correct, overall.incorrect, overall.unanswered, overall.pending_review) == (
        1,
        1,
        1,
        1,
    )
    assert overall.marks == 2 and overall.max_marks == 4
    assert overall.percentage == 50.0
    assert report.needs_review
    assert report.by_difficulty["medium"].pending_review == 1
    assert report.by_difficulty["medium"].max_marks == 1
    assert report.by_type["true_false"].unanswered == 1


def test_only_short_answers_has_no_percentage() -> None:
    report = grade_attempt([SHORT], {"4": {"text": "x"}})
    assert report.overall.percentage is None
