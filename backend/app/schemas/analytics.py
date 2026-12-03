import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.attempts import AttemptSummary
from app.schemas.quizzes import QuizSummary


class TrendPoint(BaseModel):
    attempt_id: uuid.UUID
    quiz_id: uuid.UUID
    quiz_title: str
    submitted_at: datetime
    percentage: float


class DashboardSummary(BaseModel):
    quizzes_total: int
    quizzes_draft: int
    quizzes_published: int
    documents_total: int
    attempts_submitted: int
    attempts_in_progress: int
    average_percentage: float | None
    recent_average_percentage: float | None
    best_percentage: float | None
    recent_quizzes: list[QuizSummary]
    recent_attempts: list[AttemptSummary]
    trend: list[TrendPoint]


class QuestionStat(BaseModel):
    question_id: uuid.UUID
    position: int
    prompt: str
    difficulty: str
    question_type: str
    attempts: int
    correct: int
    unanswered: int
    correct_rate: float | None


class DifficultyStat(BaseModel):
    difficulty: str
    correct: int
    total: int
    correct_rate: float | None


class QuizAnalytics(BaseModel):
    quiz_id: uuid.UUID
    title: str
    attempts_submitted: int
    average_percentage: float | None
    best_percentage: float | None
    latest_percentage: float | None
    trend: list[TrendPoint]
    by_difficulty: list[DifficultyStat]
    questions: list[QuestionStat]
