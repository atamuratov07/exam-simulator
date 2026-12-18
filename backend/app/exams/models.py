from datetime import datetime
from typing import Literal, get_args

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base import Base
from app.exams.schemas import (
    MAX_DURATION_MINUTES,
    MAX_SLUG,
    MAX_TITLE,
    MIN_DURATION_MINUTES,
    Language,
)

QuestionKind = Literal["single_choice", "matching", "written"]


def one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Exam(Base):
    __tablename__ = "exams"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(MAX_SLUG), unique=True)
    name: Mapped[dict[str, str]] = mapped_column(JSONB)
    scale: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))
    published: Mapped[dict[str, object] | None] = mapped_column(
        JSONB(none_as_null=True)
    )


class Subject(Base):
    __tablename__ = "subjects"
    __table_args__ = (UniqueConstraint("exam_id", "slug"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id"))
    slug: Mapped[str] = mapped_column(String(MAX_SLUG))
    name: Mapped[dict[str, str]] = mapped_column(JSONB)


class Topic(Base):
    __tablename__ = "topics"
    __table_args__ = (UniqueConstraint("subject_id", "slug"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))
    slug: Mapped[str] = mapped_column(String(MAX_SLUG))
    name: Mapped[dict[str, str]] = mapped_column(JSONB)
    scope: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)


class Test(Base):
    __tablename__ = "tests"
    __test__ = False  # not a pytest test class
    __table_args__ = (
        UniqueConstraint("subject_id", "slug"),
        CheckConstraint(one_of("language", get_args(Language)), name="known_language"),
        CheckConstraint(
            f"duration_minutes BETWEEN {MIN_DURATION_MINUTES} AND {MAX_DURATION_MINUTES}",
            name="duration_in_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"))
    slug: Mapped[str] = mapped_column(String(MAX_SLUG))
    title: Mapped[str] = mapped_column(String(MAX_TITLE))
    source: Mapped[str | None] = mapped_column(Text)
    language: Mapped[Language] = mapped_column(String(8))
    duration_minutes: Mapped[int] = mapped_column(Integer)
    scoring: Mapped[dict[str, object]] = mapped_column(JSONB)
    channels: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("test_id", "slug"),
        UniqueConstraint("test_id", "position"),
        CheckConstraint(one_of("kind", get_args(QuestionKind)), name="known_kind"),
        CheckConstraint("position >= 1", name="position_positive"),
        CheckConstraint(
            "(kind = 'matching') = (group_slug IS NOT NULL)",
            name="group_only_for_matching",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    test_id: Mapped[int] = mapped_column(ForeignKey("tests.id", ondelete="CASCADE"))
    slug: Mapped[str] = mapped_column(String(MAX_SLUG))
    position: Mapped[int] = mapped_column(Integer)
    kind: Mapped[QuestionKind] = mapped_column(String(16))
    group_slug: Mapped[str | None] = mapped_column(String(MAX_SLUG))
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id"), index=True)
    content: Mapped[dict[str, object]] = mapped_column(JSONB)
    # Answers and solutions: read only for grading and for review after submission.
    key: Mapped[dict[str, object]] = mapped_column(JSONB)
