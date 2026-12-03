import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin

ATTEMPT_STATUSES = ("in_progress", "graded", "needs_review")


class QuizAttempt(UUIDPrimaryKeyMixin, Base):
    """One attempt at a quiz. Questions are snapshotted at start, so later quiz
    edits never change an attempt or its result."""

    __tablename__ = "quiz_attempts"
    __table_args__ = (
        CheckConstraint(f"status IN {ATTEMPT_STATUSES}", name="status_valid"),
        Index("ix_quiz_attempts_user_started", "user_id", "started_at"),
        Index("ix_quiz_attempts_quiz_user", "quiz_id", "user_id"),
    )

    quiz_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="in_progress")
    quiz_title: Mapped[str] = mapped_column(String(200), nullable=False)
    # Full question snapshot incl. answer keys — server-side only.
    questions_snapshot_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    max_score: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    grading_status: Mapped[str | None] = mapped_column(String(16))
    breakdown_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    answers: Mapped[list["AttemptAnswer"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan", passive_deletes=True
    )


class AttemptAnswer(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "attempt_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_attempt_answers_attempt_question"),
    )

    attempt_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False
    )
    # Refers to the snapshot entry (no FK: the live question may later be edited/deleted).
    question_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    answer_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    is_correct: Mapped[bool | None] = mapped_column()
    marks_awarded: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    feedback: Mapped[str | None] = mapped_column(Text)
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    attempt: Mapped[QuizAttempt] = relationship(back_populates="answers")
