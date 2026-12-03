import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

QUIZ_STATUSES = ("draft", "published", "archived")
QUIZ_MODES = ("technical", "non_technical")
SOURCE_TYPES = ("topic", "document", "manual")
QUESTION_TYPES = ("single_choice", "multiple_select", "true_false", "short_answer")
DIFFICULTIES = ("easy", "medium", "hard")


class Quiz(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "quizzes"
    __table_args__ = (
        CheckConstraint(f"status IN {QUIZ_STATUSES}", name="status_valid"),
        CheckConstraint(f"mode IN {QUIZ_MODES}", name="mode_valid"),
        CheckConstraint(f"source_type IN {SOURCE_TYPES}", name="source_type_valid"),
        Index("ix_quizzes_owner_status", "owner_user_id", "status"),
        Index("ix_quizzes_owner_updated", "owner_user_id", "updated_at"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    topic: Mapped[str | None] = mapped_column(String(500))
    subject: Mapped[str | None] = mapped_column(String(120))
    audience: Mapped[str | None] = mapped_column(String(120))
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    source_type: Mapped[str] = mapped_column(String(16), nullable=False)
    # FK added with the documents table (Phase 3 migration).
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    settings_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    questions: Mapped[list["Question"]] = relationship(
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="Question.position",
        passive_deletes=True,
    )


class Question(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint(f"question_type IN {QUESTION_TYPES}", name="type_valid"),
        CheckConstraint(f"difficulty IN {DIFFICULTIES}", name="difficulty_valid"),
        CheckConstraint("marks >= 1 AND marks <= 10", name="marks_range"),
        Index("ix_questions_quiz_position", "quiz_id", "position"),
    )

    quiz_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    question_type: Mapped[str] = mapped_column(String(24), nullable=False)
    variant: Mapped[str] = mapped_column(String(32), nullable=False, default="standard")
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[str | None] = mapped_column(Text)
    code_language: Mapped[str | None] = mapped_column(String(40))
    code_snippet: Mapped[str | None] = mapped_column(Text)
    difficulty: Mapped[str] = mapped_column(String(8), nullable=False)
    marks: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Authoritative grading key; never serialised to quiz-taking clients.
    answer_key_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    source_reference_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    quiz: Mapped[Quiz] = relationship(back_populates="questions")
    options: Mapped[list["QuestionOption"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionOption.position",
        passive_deletes=True,
        lazy="selectin",
    )


class QuestionOption(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "question_options"
    __table_args__ = (Index("ix_question_options_question_position", "question_id", "position"),)

    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    option_text: Mapped[str] = mapped_column(Text, nullable=False)

    question: Mapped[Question] = relationship(back_populates="options")
