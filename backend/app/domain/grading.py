"""Deterministic grading of objective questions (FR-RESULT-01/02/05/06).

The backend is the only authority for scores; the LLM is never asked to grade.

Rules:
* single choice / true-false: full marks for the exact correct answer, else 0.
* multiple select: all-or-nothing — the selected set must equal the correct set.
* short answer: never auto-graded; marked ``pending_review`` and excluded from
  the score and maximum so a percentage never implies it was graded.
* unanswered auto-graded questions score 0 and count toward the maximum.
"""

from dataclasses import dataclass, field
from typing import Any

from app.domain.enums import QuestionType


@dataclass
class GradedQuestion:
    question_id: str
    outcome: str  # correct | incorrect | unanswered | pending_review
    is_correct: bool | None
    marks_awarded: float | None
    max_marks: float
    counts_toward_score: bool


@dataclass
class Tally:
    total: int = 0
    correct: int = 0
    incorrect: int = 0
    unanswered: int = 0
    pending_review: int = 0
    marks: float = 0.0
    max_marks: float = 0.0

    def add(self, g: GradedQuestion) -> None:
        self.total += 1
        setattr(self, g.outcome, getattr(self, g.outcome) + 1)
        if g.counts_toward_score:
            self.marks += g.marks_awarded or 0.0
            self.max_marks += g.max_marks

    @property
    def percentage(self) -> float | None:
        if self.max_marks <= 0:
            return None
        return round(self.marks / self.max_marks * 100, 2)


@dataclass
class GradeReport:
    graded: list[GradedQuestion]
    overall: Tally
    by_difficulty: dict[str, Tally] = field(default_factory=dict)
    by_type: dict[str, Tally] = field(default_factory=dict)

    @property
    def needs_review(self) -> bool:
        return self.overall.pending_review > 0


def _is_answered(qtype: str, answer: dict[str, Any] | None) -> bool:
    if not answer:
        return False
    if qtype in (QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_SELECT):
        return bool(answer.get("option_ids"))
    if qtype == QuestionType.TRUE_FALSE:
        return isinstance(answer.get("value"), bool)
    return bool((answer.get("text") or "").strip())


def grade_question(snapshot: dict[str, Any], answer: dict[str, Any] | None) -> GradedQuestion:
    qtype = snapshot["question_type"]
    key = snapshot.get("answer_key") or {}
    marks = float(snapshot.get("marks", 1))
    qid = str(snapshot["id"])

    if qtype == QuestionType.SHORT_ANSWER:
        return GradedQuestion(
            qid,
            "pending_review" if _is_answered(qtype, answer) else "unanswered",
            None,
            None,
            marks,
            counts_toward_score=False,
        )
    if not _is_answered(qtype, answer):
        return GradedQuestion(qid, "unanswered", False, 0.0, marks, counts_toward_score=True)
    answer = answer or {}

    if qtype in (QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_SELECT):
        chosen = {str(x) for x in answer.get("option_ids", [])}
        correct = chosen == {str(x) for x in key.get("option_ids", [])}
    elif qtype == QuestionType.TRUE_FALSE:
        correct = answer.get("value") is key.get("value")
    else:  # unknown type: never award marks silently
        correct = False
    return GradedQuestion(
        qid,
        "correct" if correct else "incorrect",
        correct,
        marks if correct else 0.0,
        marks,
        counts_toward_score=True,
    )


def grade_attempt(
    snapshot: list[dict[str, Any]], answers: dict[str, dict[str, Any]]
) -> GradeReport:
    report = GradeReport(graded=[], overall=Tally())
    for question in snapshot:
        graded = grade_question(question, answers.get(str(question["id"])))
        report.graded.append(graded)
        report.overall.add(graded)
        report.by_difficulty.setdefault(question["difficulty"], Tally()).add(graded)
        report.by_type.setdefault(question["question_type"], Tally()).add(graded)
    return report
