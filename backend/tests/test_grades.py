"""Level 2: which attempts calibration counts, and what a student's attempt gets."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.attempts import service
from app.auth.models import Identity, User
from app.auth.service import Profile, log_in
from app.exams.models import Exam, Question
from app.grades.models import Calibration
from app.grades.service import (
    Compared,
    Cut,
    Graded,
    NoGrade,
    Waiting,
    calibrate,
    grade,
)
from tests.test_attempts import open_gate

pytestmark = pytest.mark.anyio

START = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
CHOICES = {"q01": "A", "q02": "B", "q03": "A", "q04": "D", "q07": "C"}  # all right
WRITTEN = {
    "q05.a": "48000 km²",
    "q05.b": "1:11 000 000",
    "q06.a": "19:30",
    "q06.b": "42°30' E",
}


async def user(db: AsyncSession, name: str) -> int:
    await log_in(
        db,
        provider="dev",
        external_id=name,
        profile=Profile(first_name=name),
        start_param=None,
        platform=None,
        now=START,
    )
    user_id = await db.scalar(
        select(Identity.user_id).where(Identity.external_id == name)
    )
    assert user_id is not None
    return user_id


async def take(
    db: AsyncSession, name: str, test: int, answers: dict[str, str], minutes: int
) -> tuple[int, int]:
    user_id = await user(db, name)
    attempt = (await service.start(db, user_id, test, START, open_gate)).attempt
    for unit, value in answers.items():
        await service.save_answer(db, user_id, attempt.id, unit, value, START)
    await service.submit(db, user_id, attempt.id, START + timedelta(minutes=minutes))
    return user_id, attempt.id


async def test_calibration_counts_first_full_attempts_with_the_current_key(
    db: AsyncSession, test_id: int
) -> None:
    await take(db, "before", test_id, CHOICES, minutes=20)
    # Re-imported without q08: the attempt above no longer matches.
    await db.execute(
        delete(Question).where(Question.test_id == test_id, Question.slug == "q08")
    )
    await db.commit()

    await take(db, "aziza", test_id, CHOICES, minutes=20)
    await take(db, "aziza", test_id, CHOICES, minutes=25)
    wrong = {"q01": "B", "q04": "A", "q07": "A"}
    await take(db, "bobur", test_id, CHOICES | wrong, minutes=20)
    await take(db, "lazy", test_id, {"q01": "A"}, minutes=20)
    await take(db, "fast", test_id, CHOICES | WRITTEN, minutes=2)
    gone, _ = await take(db, "gone", test_id, CHOICES, minutes=20)
    await db.execute(delete(User).where(User.id == gone))
    # The key of q01 is fixed after everyone was graded with the old one.
    await db.execute(
        update(Question)
        .where(Question.test_id == test_id, Question.slug == "q01")
        .values(key=Question.key.op("||")({"answer": "B"}))
    )
    await db.commit()

    await calibrate(db)
    [summary] = await calibrate(db)  # a second run replaces the row

    row = await db.get(Calibration, test_id)
    assert row is not None
    assert len(row.units) == 9
    # aziza now has q01 wrong (4 right), bobur has it right (3 right).
    assert row.counts == [0, 0, 0, 1, 1, 0, 0, 0, 0, 0]
    assert row.points is None
    assert summary.left_out == {
        "changed_test": 1,
        "retake": 1,
        "unanswered": 1,
        "too_fast": 1,
        "deleted_user": 1,
    }


async def test_an_attempt_is_placed_in_its_test_table(
    db: AsyncSession, test_id: int
) -> None:
    aziza, first = await take(db, "aziza", test_id, CHOICES, minutes=20)  # 5 right
    _, retake = await take(db, "aziza", test_id, CHOICES, minutes=20)
    units = list((await service.copy_test(db, test_id)).keys)
    # PostgreSQL's JSONB reorders an object's keys, shortest first: A+ comes back after C.
    await db.execute(
        update(Exam).values(
            scale={"max": 100, "grades": {"A+": 90, "A": 80, "B": 60, "C": 40}}
        )
    )

    assert await grade(db, aziza, first, START) == Waiting(state="waiting", needed=30)

    # 10 of 40 students scored below 5.
    counts = [2, 3, 5, 0, 0, 20, 10, 0, 0, 0, 0]
    row = Calibration(test_id=test_id, units=units, counts=counts, points=None)
    db.add(row)
    await db.commit()
    assert await grade(db, aziza, first, START) == Compared(
        state="compared", better_than=25, needed=60
    )

    for score, expected in [(80.0, "A"), (39.9, None)]:
        row.points = [0.0] * 5 + [score] + [100.0] * 5
        await db.commit()
        assert await grade(db, aziza, first, START) == Graded(
            state="graded",
            better_than=25,
            score=score,
            grade=expected,
            lowest=Cut(grade="C", score=40),
        )

    assert await grade(db, aziza, retake, START) == NoGrade(
        state="none", reason="retake"
    )
    row.units, row.counts, row.points = units[:-1], counts[:-1], None
    await db.commit()
    assert await grade(db, aziza, first, START) == NoGrade(
        state="none", reason="changed"
    )
