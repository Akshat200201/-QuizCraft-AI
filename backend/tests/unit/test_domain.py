import pytest

from app.domain.enums import Difficulty, QuestionType, QuizMode, RequestedQuestionType, Variant
from app.domain.mode_detection import detect_mode
from app.domain.planning import allocate_counts, build_plan
from app.domain.text import clean_text, is_near_duplicate, similarity


@pytest.mark.parametrize(
    ("total", "weights", "expected"),
    [
        (10, {"easy": 30, "medium": 50, "hard": 20}, {"easy": 3, "medium": 5, "hard": 2}),
        (7, {"easy": 34, "medium": 33, "hard": 33}, {"easy": 3, "medium": 2, "hard": 2}),
        (5, {"easy": 100, "medium": 0, "hard": 0}, {"easy": 5, "medium": 0, "hard": 0}),
        (1, {"a": 1, "b": 1, "c": 1}, {"a": 1, "b": 0, "c": 0}),
    ],
)
def test_allocate_counts(total: int, weights: dict[str, int], expected: dict[str, int]) -> None:
    result = allocate_counts(total, weights)
    assert result == expected
    assert sum(result.values()) == total


def test_build_plan_respects_mix_and_types() -> None:
    plan = build_plan(
        10,
        {Difficulty.EASY: 30, Difficulty.MEDIUM: 50, Difficulty.HARD: 20},
        [
            RequestedQuestionType.SINGLE_CHOICE,
            RequestedQuestionType.SCENARIO_MCQ,
            RequestedQuestionType.TRUE_FALSE,
        ],
    )
    assert [s.number for s in plan] == list(range(1, 11))
    assert sum(s.difficulty is Difficulty.EASY for s in plan) == 3
    assert sum(s.difficulty is Difficulty.HARD for s in plan) == 2
    scenario = [s for s in plan if s.variant_hint is Variant.SCENARIO]
    assert scenario and all(s.question_type is QuestionType.SINGLE_CHOICE for s in scenario)
    assert {s.question_type for s in plan} == {QuestionType.SINGLE_CHOICE, QuestionType.TRUE_FALSE}


@pytest.mark.parametrize(
    ("topic", "expected"),
    [
        ("Python list comprehensions", QuizMode.TECHNICAL),
        ("SQL joins and indexes", QuizMode.TECHNICAL),
        ("React hooks for beginners", QuizMode.TECHNICAL),
        ("The French Revolution", QuizMode.NON_TECHNICAL),
        ("Workplace code of conduct", QuizMode.NON_TECHNICAL),
        ("Class struggle in Marxist theory", QuizMode.NON_TECHNICAL),
        ("Effective negotiation skills", QuizMode.NON_TECHNICAL),
    ],
)
def test_detect_mode(topic: str, expected: QuizMode) -> None:
    assert detect_mode(topic).mode is expected


def test_detect_mode_from_code_sample() -> None:
    assert detect_mode("Quiz", "def add(a, b):\n    return a + b").mode is QuizMode.TECHNICAL


def test_clean_text_strips_controls_and_collapses_space() -> None:
    assert clean_text("  Hello\x00   world \r\n\r\n\r\n\r\nNext\u00a0\u00a0line ") == (
        "Hello world\n\nNext line"
    )


def test_near_duplicate_detection() -> None:
    assert similarity("What is a Python list?", "what is a python list") == 1.0
    assert is_near_duplicate("What is a Python list?", ["What is a python list ?"])
    assert not is_near_duplicate("What is a Python list?", ["How do tuples differ from sets?"])
