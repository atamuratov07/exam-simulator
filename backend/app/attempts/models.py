from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    column,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.attempts.schemas import MAX_UNIT
from app.core.base import Base, unique_where
from app.exams.schemas import MAX_ANSWER, MAX_SLUG


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (
        unique_where(
            "uq_attempts_one_open",
            "user_id",
            "test_id",
            where=column("submitted_at").is_(None),
        ),
        # Deleting a user keeps their submitted attempts and must delete the open ones.
        CheckConstraint(
            "user_id IS NOT NULL OR submitted_at IS NOT NULL", name="owner_or_submitted"
        ),
        CheckConstraint("deadline_at > started_at", name="deadline_after_start"),
        CheckConstraint(
            "(submitted_at IS NULL) = (score IS NULL)", name="scored_when_submitted"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    test_id: Mapped[int | None] = mapped_column(
        ForeignKey("tests.id", ondelete="SET NULL"), index=True
    )
    content: Mapped[dict[str, object]] = mapped_column(JSONB)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[int | None] = mapped_column(Integer)


class AttemptAnswer(Base):
    __tablename__ = "attempt_answers"

    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("attempts.id", ondelete="CASCADE"), primary_key=True
    )
    unit: Mapped[str] = mapped_column(String(MAX_UNIT), primary_key=True)
    topic: Mapped[str] = mapped_column(String(MAX_SLUG))
    value: Mapped[str | None] = mapped_column(String(MAX_ANSWER))
    correct: Mapped[bool | None] = mapped_column(Boolean)
