"""ORM models. Import every model module here so Alembic autogenerate sees it."""

from app.db.base import Base
from app.models.attempt import AttemptAnswer, QuizAttempt
from app.models.document import Document, DocumentSection
from app.models.generation import GenerationJob
from app.models.quiz import Question, QuestionOption, Quiz
from app.models.user import RefreshToken, User

__all__ = [
    "AttemptAnswer",
    "Base",
    "Document",
    "DocumentSection",
    "GenerationJob",
    "Question",
    "QuestionOption",
    "Quiz",
    "QuizAttempt",
    "RefreshToken",
    "User",
]
