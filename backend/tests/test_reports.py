from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.attempts import service
from app.auth.models import Identity, User
from app.auth.service import Profile, log_in
from app.events.service import record
from app.reports.service import build, render
from tests.test_attempts import open_gate

pytestmark = pytest.mark.anyio

DAY1 = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)  # 05:00 in Tashkent


async def user(db: AsyncSession, name: str, source: str | None, at: datetime) -> int:
    await log_in(
        db,
        provider="dev",
        external_id=name,
        profile=Profile(first_name=name),
        start_param=source,
        platform=None,
        now=at,
    )
    user_id = await db.scalar(
        select(Identity.user_id).where(Identity.external_id == name)
    )
    assert user_id is not None
    return user_id


async def take(
    db: AsyncSession, user_id: int, test: int, at: datetime, answers: dict[str, str]
) -> int:
    attempt = await service.start(db, user_id, test, at, open_gate)
    for unit, value in answers.items():
        await service.save_answer(db, user_id, attempt.attempt.id, unit, value, at)
    return attempt.attempt.id


async def test_report_counts_a_fixed_set_of_attempts(
    db: AsyncSession, test_id: int
) -> None:
    hour = timedelta(hours=1)
    old = await user(db, "old", "channel", DAY1 - timedelta(days=6))
    aziza = await user(db, "aziza", "channel", DAY1)
    bobur = await user(db, "bobur", None, DAY1)
    gone = await user(db, "gone", "ads", DAY1)

    tapped = await take(db, aziza, test_id, DAY1 + 4 * hour, {"q01": "C"})
    await service.discard(db, aziza, tapped, DAY1 + 4 * hour)
    first = await take(db, aziza, test_id, DAY1 + 5 * hour, {"q01": "A", "q02": "B"})
    await service.submit(db, aziza, first, DAY1 + 5 * hour + timedelta(minutes=20))
    await take(db, aziza, test_id, DAY1 + 30 * hour, {})  # runs out of time
    await take(db, bobur, test_id, DAY1 + 7 * hour, {})  # left open, never read
    third = await take(db, old, test_id, DAY1 + 8 * hour, {"q01": "B"})
    await service.submit(db, old, third, DAY1 + 8 * hour + timedelta(minutes=10))
    fourth = await take(db, gone, test_id, DAY1 + 9 * hour, {})
    await service.submit(db, gone, fourth, DAY1 + 9 * hour + timedelta(minutes=5))
    # 00:30 on December 3 in Tashkent: after the period. Starting it submits the one
    # that ran out of time.
    await take(db, aziza, test_id, DAY1 + 43.5 * hour, {})
    for who, at in [(aziza, DAY1), (gone, DAY1), (bobur, DAY1 + 100 * hour)]:
        record(db, who, "link_opened", at, target="site")
    await db.execute(delete(User).where(User.id == gone))
    await db.commit()

    report = await build(
        db, date(2026, 12, 1), date(2026, 12, 2), hardest_min_answers=4
    )

    numbers = report.sources
    assert set(numbers) == {"all", "channel", "direct"}
    assert [numbers["all"].new_users, numbers["channel"].new_users] == [2, 1]
    assert [(n.started, n.submitted, n.by_deadline) for n in numbers.values()] == [
        (5, 4, 1),
        (3, 3, 1),
        (1, 0, 0),
    ]
    assert [n.discarded for n in numbers.values()] == [1, 1, 0]
    assert (
        numbers["all"].median_minutes == 15 and numbers["channel"].median_minutes == 20
    )
    assert (
        numbers["all"].active_students == 2 and numbers["all"].returning_students == 1
    )
    assert [numbers["all"].link_opens, numbers["channel"].link_opens] == [2, 1]
    assert report.links == {"site": 2}
    assert [(t.name, t.count, t.value) for t in report.tests] == [
        ("example/geography/sample", 4, 0.05)
    ]
    assert [(t.name, t.count, t.value) for t in report.topics] == [
        ("example/geography climate", 12, 0.0),
        ("example/geography maps", 20, 0.05),
        ("example/geography hydrosphere", 8, 0.125),
    ]
    assert [q.name.split()[1] for q in report.hardest[-2:]] == ["q01", "q02"]
    assert report.hardest[0].value == 0 and len(report.hardest) == 10

    lines = render(report).splitlines()
    assert ["completion", "rate", "80%", "100%", "0%"] in [
        line.split() for line in lines
    ]
