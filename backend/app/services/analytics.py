"""Dashboard metrics and quiz-level analytics (FR-DASH-03, FR-ANALYTICS-01..03).

Aggregates only the signed-in user's own data. Percentages are over
auto-graded marks; short answers awaiting review are excluded (FR-RESULT-06).
"""

import uuid
from collections import defaultdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.grading import grade_attempt
from app.models.attempt import AttemptAnswer, QuizAttempt
from app.models.document import Document
from app.models.quiz import Question, Quiz
from app.schemas.analytics import (
    DashboardSummary,
    DifficultyStat,
    QuestionStat,
    QuizAnalytics,
    TrendPoint,
)
from app.schemas.common import PageParams
from app.schemas.quizzes import QuizListFilters
from app.services.attempts import DIFFICULTY_ORDER, AttemptService
from app.services.quizzes import QuizService

TREND_POINTS = 20
RECENT_WINDOW = 5


def _round(value: float | None) -> float | None:
    return round(value, 2) if value is not None else None


def _trend(attempts: list[QuizAttempt]) -> list[TrendPoint]:
    return [
        TrendPoint(
            attempt_id=a.id,
            quiz_id=a.quiz_id,
            quiz_title=a.quiz_title,
            submitted_at=a.submitted_at,
            percentage=float(a.percentage),
        )
        for a in attempts
        if a.submitted_at is not None and a.percentage is not None
    ]


class AnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def dashboard(self, user_id: uuid.UUID) -> DashboardSummary:
        status_rows = await self.session.execute(
            select(Quiz.status, func.count(Quiz.id))
            .where(Quiz.owner_user_id == user_id, Quiz.status != "archived")
            .group_by(Quiz.status)
        )
        by_status = {s: int(n) for s, n in status_rows.all()}
        documents_total = await self.session.scalar(
            select(func.count(Document.id)).where(
                Document.user_id == user_id, Document.deleted_at.is_(None)
            )
        )
        attempt_rows = await self.session.execute(
            select(QuizAttempt.status, func.count(QuizAttempt.id))
            .where(QuizAttempt.user_id == user_id)
            .group_by(QuizAttempt.status)
        )
        by_attempt_status = {s: int(n) for s, n in attempt_rows.all()}
        stats = (
            await self.session.execute(
                select(func.avg(QuizAttempt.percentage), func.max(QuizAttempt.percentage)).where(
                    QuizAttempt.user_id == user_id, QuizAttempt.percentage.is_not(None)
                )
            )
        ).one()
        recent = list(
            await self.session.scalars(
                select(QuizAttempt)
                .where(
                    QuizAttempt.user_id == user_id,
                    QuizAttempt.status != "in_progress",
                    QuizAttempt.percentage.is_not(None),
                )
                .order_by(QuizAttempt.submitted_at.desc())
                .limit(TREND_POINTS)
            )
        )
        window = [float(a.percentage) for a in recent[:RECENT_WINDOW] if a.percentage is not None]
        recent_avg = sum(window) / len(window) if window else None

        quizzes = await QuizService(self.session).list_quizzes(
            user_id, QuizListFilters(), PageParams(page=1, page_size=RECENT_WINDOW)
        )
        attempts = await AttemptService(self.session).history(
            user_id, PageParams(page=1, page_size=RECENT_WINDOW)
        )
        return DashboardSummary(
            quizzes_total=sum(by_status.values()),
            quizzes_draft=by_status.get("draft", 0),
            quizzes_published=by_status.get("published", 0),
            documents_total=int(documents_total or 0),
            attempts_submitted=sum(n for s, n in by_attempt_status.items() if s != "in_progress"),
            attempts_in_progress=by_attempt_status.get("in_progress", 0),
            average_percentage=_round(float(stats[0])) if stats[0] is not None else None,
            recent_average_percentage=_round(recent_avg),
            best_percentage=_round(float(stats[1])) if stats[1] is not None else None,
            recent_quizzes=quizzes.items,
            recent_attempts=attempts.items,
            trend=list(reversed(_trend(recent))),
        )

    async def quiz(self, user_id: uuid.UUID, quiz_id: uuid.UUID) -> QuizAnalytics:
        quiz = await QuizService(self.session).get_owned(user_id, quiz_id)
        attempts = list(
            await self.session.scalars(
                select(QuizAttempt)
                .where(
                    QuizAttempt.quiz_id == quiz.id,
                    QuizAttempt.user_id == user_id,
                    QuizAttempt.status != "in_progress",
                )
                .order_by(QuizAttempt.submitted_at)
            )
        )
        answers: dict[uuid.UUID, dict[str, dict[str, Any]]] = defaultdict(dict)
        if attempts:
            rows = await self.session.scalars(
                select(AttemptAnswer).where(AttemptAnswer.attempt_id.in_([a.id for a in attempts]))
            )
            for row in rows:
                answers[row.attempt_id][str(row.question_id)] = row.answer_json

        # Per-question stats are keyed by question id across snapshots; questions
        # that were later deleted still appear with their snapshot prompt.
        q_stats: dict[str, dict[str, Any]] = {}
        diff: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for attempt in attempts:
            report = grade_attempt(attempt.questions_snapshot_json, answers[attempt.id])
            snapshot = {q["id"]: q for q in attempt.questions_snapshot_json}
            for g in report.graded:
                q = snapshot[g.question_id]
                stat = q_stats.setdefault(
                    g.question_id,
                    {
                        "question": q,
                        "attempts": 0,
                        "correct": 0,
                        "unanswered": 0,
                        "graded": 0,
                    },
                )
                stat["question"] = q  # latest snapshot wins
                stat["attempts"] += 1
                if g.outcome == "unanswered":
                    stat["unanswered"] += 1
                if g.counts_toward_score:
                    stat["graded"] += 1
                    diff[q["difficulty"]][1] += 1
                    if g.is_correct:
                        stat["correct"] += 1
                        diff[q["difficulty"]][0] += 1

        live_positions = {
            str(q.id): q.position
            for q in await self.session.scalars(select(Question).where(Question.quiz_id == quiz.id))
        }
        questions = sorted(
            (
                QuestionStat(
                    question_id=uuid.UUID(qid),
                    position=live_positions.get(qid, s["question"]["position"]),
                    prompt=s["question"]["prompt"],
                    difficulty=s["question"]["difficulty"],
                    question_type=s["question"]["question_type"],
                    attempts=s["attempts"],
                    correct=s["correct"],
                    unanswered=s["unanswered"],
                    correct_rate=_round(s["correct"] / s["graded"] * 100) if s["graded"] else None,
                )
                for qid, s in q_stats.items()
            ),
            key=lambda s: s.position,
        )
        percentages = [float(a.percentage) for a in attempts if a.percentage is not None]
        return QuizAnalytics(
            quiz_id=quiz.id,
            title=quiz.title,
            attempts_submitted=len(attempts),
            average_percentage=_round(sum(percentages) / len(percentages)) if percentages else None,
            best_percentage=max(percentages) if percentages else None,
            latest_percentage=percentages[-1] if percentages else None,
            trend=_trend(attempts)[-TREND_POINTS:],
            by_difficulty=[
                DifficultyStat(
                    difficulty=d,
                    correct=diff[d][0],
                    total=diff[d][1],
                    correct_rate=_round(diff[d][0] / diff[d][1] * 100) if diff[d][1] else None,
                )
                for d in DIFFICULTY_ORDER
                if d in diff
            ],
            questions=questions,
        )
