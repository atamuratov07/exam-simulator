"""Level 2: which attempts calibration counts, graded with the test's current key."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.attempts import service
from app.auth.models import Identity, User
from app.auth.service import Profile, log_in
from app.exams.models import Question
from app.grades.models import Calibration
from app.grades.service import calibrate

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
) -> int:
    user_id = await user(db, name)
    attempt = (await service.start(db, user_id, test, START)).attempt
    for unit, value in answers.items():
        await service.save_answer(db, user_id, attempt.id, unit, value, START)
    await service.submit(db, user_id, attempt.id, START + timedelta(minutes=minutes))
    return user_id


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
    gone = await take(db, "gone", test_id, CHOICES, minutes=20)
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
