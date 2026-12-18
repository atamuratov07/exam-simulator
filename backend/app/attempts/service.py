from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, assert_never, cast

from sqlalchemy import Select, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.attempts.grading import accepts, expected, is_correct, max_score, score
from app.attempts.models import Attempt, AttemptAnswer
from app.attempts.schemas import AttemptCopy, Result, TestCopy
from app.events.service import record
from app.exams.models import Exam, Question, Subject, Test, Topic

# Answers saved this long after the deadline still count.
SAVE_GRACE = timedelta(seconds=5)

type ErrorCode = Literal[
    "test_not_found",
    "attempt_not_found",
    "attempt_submitted",
    "attempt_open",
    "bad_answer",
    "channels_required",
]
type Fields = dict[str, object]
# Given a test's channels, returns those the student hasn't joined.
type Gate = Callable[[list[str]], Awaitable[list[str]]]


class AttemptError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code: ErrorCode = code
        self.message = message


@dataclass(frozen=True)
class AttemptView:
    attempt: Attempt
    copy: AttemptCopy
    answers: dict[str, AttemptAnswer]
    max_score: int
    seconds: int | None


@dataclass(frozen=True)
class Listed:
    attempt: Attempt
    test: TestCopy
    max_score: int


@dataclass(frozen=True)
class Review:
    view: AttemptView
    results: list[Result]


def copy_of(attempt: Attempt) -> AttemptCopy:
    return AttemptCopy.model_validate(attempt.content)


def is_expired(attempt: Attempt, now: datetime) -> bool:
    return attempt.submitted_at is None and now > attempt.deadline_at + SAVE_GRACE


def seconds_taken(attempt: Attempt) -> int | None:
    if attempt.submitted_at is None:
        return None
    end = min(attempt.submitted_at, attempt.deadline_at)
    return int((end - attempt.started_at).total_seconds())


def by_deadline(attempt: Attempt) -> bool:
    return (
        attempt.submitted_at is not None and attempt.submitted_at >= attempt.deadline_at
    )


async def settle(
    db: AsyncSession, query: Select[Attempt], now: datetime
) -> Attempt | None:
    attempt = await db.scalar(
        query.with_for_update().execution_options(populate_existing=True)
    )
    if attempt is not None and is_expired(attempt, now):
        await close(db, attempt, attempt.deadline_at)
        await db.commit()
    return attempt


async def attempt_of(
    db: AsyncSession, user_id: int, attempt_id: int, now: datetime
) -> Attempt:
    query = select(Attempt).where(Attempt.id == attempt_id, Attempt.user_id == user_id)
    attempt = await settle(db, query, now)
    if attempt is None:
        raise AttemptError("attempt_not_found", "Attempt not found")
    return attempt


async def open_attempt_of(
    db: AsyncSession, user_id: int, attempt_id: int, now: datetime
) -> Attempt:
    attempt = await attempt_of(db, user_id, attempt_id, now)
    if attempt.submitted_at is not None:
        raise AttemptError("attempt_submitted", "The attempt is submitted")
    return attempt


async def answers(db: AsyncSession, attempt: Attempt) -> dict[str, AttemptAnswer]:
    rows = await db.scalars(
        select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id)
    )
    return {row.unit: row for row in rows}


async def view(db: AsyncSession, attempt: Attempt) -> AttemptView:
    copy = copy_of(attempt)
    return AttemptView(
        attempt,
        copy,
        await answers(db, attempt),
        max_score(copy.test.scoring, copy.keys),
        seconds_taken(attempt),
    )


async def close(db: AsyncSession, attempt: Attempt, at: datetime) -> None:
    assert attempt.user_id is not None
    copy = copy_of(attempt)
    saved = await answers(db, attempt)
    results: dict[str, bool] = {}
    for unit, key in copy.keys.items():
        answer = saved.get(unit)
        if answer is None:
            answer = AttemptAnswer(
                attempt_id=attempt.id, unit=unit, topic=key.topic, value=None
            )
            db.add(answer)
        answer.correct = results[unit] = is_correct(key.answer, answer.value)
    attempt.score = score(copy.test.scoring, results)
    attempt.submitted_at = at
    record(
        db,
        attempt.user_id,
        "attempt_submitted",
        at,
        test=copy.test.path,
        score=attempt.score,
        max=max_score(copy.test.scoring, results),
        seconds=seconds_taken(attempt),
        auto=by_deadline(attempt),
    )


async def start(
    db: AsyncSession, user_id: int, test_id: int, now: datetime, gate: Gate
) -> AttemptView:
    open_attempt = select(Attempt).where(
        Attempt.user_id == user_id,
        Attempt.test_id == test_id,
        Attempt.submitted_at.is_(None),
    )
    attempt = await settle(db, open_attempt, now)
    if attempt is None or attempt.submitted_at is not None:
        attempt = await create(db, user_id, test_id, open_attempt, now, gate)
    return await view(db, attempt)


async def create(
    db: AsyncSession,
    user_id: int,
    test_id: int,
    open_attempt: Select[Attempt],
    now: datetime,
    gate: Gate,
) -> Attempt:
    copy = await copy_test(db, test_id)
    channels = await db.scalar(select(Test.channels).where(Test.id == test_id))
    if channels and (missing := await gate(channels)):
        for channel in missing:
            record(db, user_id, "gate_shown", now, test=copy.test.path, channel=channel)
        await db.commit()
        raise AttemptError("channels_required", "Join the test's channels first")
    attempt = Attempt(
        user_id=user_id,
        test_id=test_id,
        content=copy.model_dump(mode="json"),
        started_at=now,
        deadline_at=now + timedelta(minutes=copy.test.duration_minutes),
    )
    try:
        async with db.begin_nested():
            db.add(attempt)
    except IntegrityError:
        existing = await db.scalar(open_attempt)
        assert existing is not None
        return existing
    record(db, user_id, "attempt_started", now, test=copy.test.path)
    await db.commit()
    return attempt


async def copy_test(db: AsyncSession, test_id: int) -> AttemptCopy:
    row = (
        await db.execute(
            select(Test, Subject.slug, Subject.name, Exam.slug)
            .join(Subject, Test.subject_id == Subject.id)
            .join(Exam, Subject.exam_id == Exam.id)
            .where(Test.id == test_id)
        )
    ).one_or_none()
    if row is None:
        raise AttemptError("test_not_found", "Test not found")
    test, subject, subject_name, exam = row
    rows = await db.execute(
        select(Question, Topic.slug, Topic.name)
        .join(Topic, Question.topic_id == Topic.id)
        .where(Question.test_id == test_id)
        .order_by(Question.position)
    )
    topics: Fields = {}
    questions: list[Fields] = []
    keys: dict[str, Fields] = {}
    for question, topic, name in rows:
        shown, question_keys = copy_question(question, topic)
        topics[topic] = name
        questions.append(shown)
        keys |= question_keys
    return AttemptCopy.model_validate(
        {
            "test": {
                "exam": exam,
                "subject": subject,
                "slug": test.slug,
                "subject_name": subject_name,
                "title": test.title,
                "source": test.source,
                "language": test.language,
                "duration_minutes": test.duration_minutes,
                "scoring": test.scoring,
            },
            "topics": topics,
            "questions": questions,
            "keys": keys,
        }
    )


def copy_question(question: Question, topic: str) -> tuple[Fields, dict[str, Fields]]:
    shown = {
        **question.content,
        "kind": question.kind,
        "slug": question.slug,
        "topic": topic,
    }
    match question.kind:
        case "single_choice":
            return copy_choices(question, topic, shown)
        case "matching":
            return copy_choices(question, topic, shown | {"group": question.group_slug})
        case "written":
            parts: list[Fields] = []
            keys: dict[str, Fields] = {}
            for part, key in zip(
                cast(list[Fields], question.content["parts"]),
                cast(list[Fields], question.key["parts"]),
                strict=True,
            ):
                unit = f"{question.slug}.{part['label']}"
                parts.append(part | {"unit": unit})
                keys[unit] = {
                    "topic": topic,
                    "answer": key["answer"],
                    "solution": key["solution"],
                }
            return shown | {"parts": parts}, keys
        case _:
            assert_never(question.kind)


def copy_choices(
    question: Question, topic: str, shown: Fields
) -> tuple[Fields, dict[str, Fields]]:
    options = cast(list[str] | None, shown.get("options"))
    count = len(options) if options is not None else shown["option_count"]
    key = {
        "topic": topic,
        "answer": {"kind": "choice", "letter": question.key["answer"], "count": count},
        "solution": question.key["solution"],
    }
    shown = shown | {"unit": question.slug, "options": options, "option_count": count}
    return shown, {question.slug: key}


async def get(
    db: AsyncSession, user_id: int, attempt_id: int, now: datetime
) -> AttemptView:
    attempt = await attempt_of(db, user_id, attempt_id, now)
    await db.commit()
    return await view(db, attempt)


async def save_answer(
    db: AsyncSession,
    user_id: int,
    attempt_id: int,
    unit: str,
    value: str | None,
    now: datetime,
) -> None:
    attempt = await open_attempt_of(db, user_id, attempt_id, now)
    key = copy_of(attempt).keys.get(unit)
    if key is None:
        raise AttemptError("bad_answer", f"No unit {unit!r} in this attempt")
    value = (value or "").strip() or None
    if value is not None and not accepts(key.answer, value):
        raise AttemptError("bad_answer", f"Not an answer to {unit!r}")
    statement = insert(AttemptAnswer).values(
        attempt_id=attempt.id, unit=unit, topic=key.topic, value=value
    )
    await db.execute(
        statement.on_conflict_do_update(
            index_elements=["attempt_id", "unit"],
            set_={"value": statement.excluded.value},
        )
    )
    await db.commit()


async def submit(
    db: AsyncSession, user_id: int, attempt_id: int, now: datetime
) -> AttemptView:
    attempt = await attempt_of(db, user_id, attempt_id, now)
    if attempt.submitted_at is None:
        await close(db, attempt, now)
    await db.commit()
    return await view(db, attempt)


async def list_attempts(db: AsyncSession, user_id: int, now: datetime) -> list[Listed]:
    expired = await db.scalars(
        select(Attempt.id).where(
            Attempt.user_id == user_id,
            Attempt.submitted_at.is_(None),
            Attempt.deadline_at < now - SAVE_GRACE,
        )
    )
    for attempt_id in expired.all():
        await attempt_of(db, user_id, attempt_id, now)
    await db.commit()

    key = func.jsonb_object_keys(Attempt.content["keys"]).column_valued("unit")
    units = select(func.array_agg(key)).scalar_subquery()
    rows = await db.execute(
        select(Attempt, Attempt.content["test"], units)
        .options(defer(Attempt.content))
        .where(Attempt.user_id == user_id)
        .order_by(Attempt.started_at.desc())
    )
    listed: list[Listed] = []
    for attempt, test, attempt_units in rows:
        copy = TestCopy.model_validate(test)
        listed.append(Listed(attempt, copy, max_score(copy.scoring, attempt_units)))
    return listed


async def discard(
    db: AsyncSession, user_id: int, attempt_id: int, now: datetime
) -> None:
    attempt = await open_attempt_of(db, user_id, attempt_id, now)
    record(db, user_id, "attempt_discarded", now, test=copy_of(attempt).test.path)
    await db.delete(attempt)
    await db.commit()


async def review(
    db: AsyncSession, user_id: int, attempt_id: int, now: datetime
) -> Review:
    attempt = await attempt_of(db, user_id, attempt_id, now)
    if attempt.submitted_at is None:
        raise AttemptError("attempt_open", "Submit the attempt first")
    record(db, user_id, "review_opened", now, test=copy_of(attempt).test.path)
    await db.commit()
    attempt_view = await view(db, attempt)
    results: list[Result] = []
    for unit, key in attempt_view.copy.keys.items():
        answer = attempt_view.answers[unit]
        assert answer.correct is not None
        results.append(
            Result(
                unit=unit,
                value=answer.value,
                correct=answer.correct,
                expected=expected(key.answer),
                solution=key.solution,
            )
        )
    return Review(attempt_view, results)
