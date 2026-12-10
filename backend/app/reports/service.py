from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from statistics import fmean, median

from pydantic import TypeAdapter
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.attempts.grading import max_score
from app.attempts.models import Attempt, AttemptAnswer
from app.attempts.schemas import test_path
from app.attempts.service import by_deadline, seconds_taken
from app.auth.models import User
from app.core.config import TIMEZONE
from app.core.timeutils import local_day
from app.events.models import Event, EventName
from app.exams.schemas import Scoring

ALL = "all"
DIRECT = "direct"
HARDEST = 10
HARDEST_MIN_ANSWERS = 5
COUNTED_EVENTS: list[EventName] = ["link_opened", "attempt_discarded"]

SCORING: TypeAdapter[Scoring] = TypeAdapter(Scoring)


@dataclass
class Numbers:
    new_users: int = 0
    started: int = 0
    submitted: int = 0
    by_deadline: int = 0
    durations: list[int] = field(default_factory=list[int])
    days: dict[int, set[date]] = field(default_factory=dict[int, set[date]])
    events: Counter[EventName] = field(default_factory=Counter[EventName])

    @property
    def discarded(self) -> int:
        return self.events["attempt_discarded"]

    @property
    def link_opens(self) -> int:
        return self.events["link_opened"]

    @property
    def active_students(self) -> int:
        return len(self.days)

    @property
    def returning_students(self) -> int:
        return sum(len(days) >= 2 for days in self.days.values())

    @property
    def completion(self) -> float | None:
        return self.submitted / self.started if self.started else None

    @property
    def deadline_share(self) -> float | None:
        return self.by_deadline / self.submitted if self.submitted else None

    @property
    def median_minutes(self) -> float | None:
        return median(self.durations) / 60 if self.durations else None


@dataclass(frozen=True)
class Share:
    name: str
    count: int
    value: float


@dataclass
class Report:
    first: date
    last: date
    sources: dict[str, Numbers]
    tests: list[Share]
    topics: list[Share]
    hardest: list[Share]
    links: dict[str, int]


def utc_range(first: date, last: date) -> tuple[datetime, datetime]:
    start = datetime.combine(first, time(), TIMEZONE)
    return start, datetime.combine(last + timedelta(days=1), time(), TIMEZONE)


async def build(
    db: AsyncSession,
    first: date,
    last: date,
    *,
    hardest_min_answers: int = HARDEST_MIN_ANSWERS,
) -> Report:
    start, end = utc_range(first, last)
    sources: dict[str, Numbers] = defaultdict(Numbers)
    sources[ALL] = Numbers()

    def counted(source: str | None) -> list[Numbers]:
        return [sources[ALL]] if source is None else [sources[ALL], sources[source]]

    source = func.coalesce(User.start_param, DIRECT)
    new_users = await db.execute(
        select(source, func.count())
        .where(User.created_at >= start, User.created_at < end)
        .group_by(source)
    )
    for name, count in new_users:
        for numbers in counted(name):
            numbers.new_users += count

    attempts = await db.execute(
        select(Attempt, source.label("source"))
        .outerjoin(User, Attempt.user_id == User.id)
        .where(Attempt.started_at >= start, Attempt.started_at < end)
    )
    for attempt, name in attempts:
        seconds = seconds_taken(attempt)
        for numbers in counted(None if attempt.user_id is None else name):
            numbers.started += 1
            if seconds is None:
                continue
            numbers.submitted += 1
            numbers.by_deadline += by_deadline(attempt)
            numbers.durations.append(seconds)
            if attempt.user_id is not None:
                day = local_day(attempt.started_at)
                numbers.days.setdefault(attempt.user_id, set()).add(day)

    links: dict[str, int] = {}
    target = Event.properties["target"].astext
    deleted = Event.user_id.is_(None)
    events = await db.execute(
        select(Event.name, target, source, deleted, func.count())
        .outerjoin(User, Event.user_id == User.id)
        .where(Event.name.in_(COUNTED_EVENTS))
        .where(Event.created_at >= start, Event.created_at < end)
        .group_by(Event.name, target, source, deleted)
    )
    for event, link, user_source, gone, count in events:
        if link is not None:
            links[link] = links.get(link, 0) + count
        for numbers in counted(None if gone else user_source):
            numbers.events[event] += count

    test = Attempt.content["test"]
    exam, subject, slug = (test[k].astext for k in ("exam", "subject", "slug"))
    submitted = (
        select(
            Attempt.id,
            Attempt.score,
            exam.label("exam"),
            subject.label("subject"),
            slug.label("slug"),
            test["scoring"].label("scoring"),
        )
        .where(Attempt.started_at >= start, Attempt.started_at < end)
        .where(Attempt.submitted_at.is_not(None))
        .subquery()
    )
    by_subject = (submitted.c.exam, submitted.c.subject)
    by_test = (*by_subject, submitted.c.slug)
    units = (
        select(
            AttemptAnswer.attempt_id, func.array_agg(AttemptAnswer.unit).label("units")
        )
        .group_by(AttemptAnswer.attempt_id)
        .subquery()
    )
    scores = await db.execute(
        select(*by_test, submitted.c.score, submitted.c.scoring, units.c.units).join(
            units, units.c.attempt_id == submitted.c.id
        )
    )
    shares: dict[str, list[float]] = defaultdict(list[float])
    for exam_slug, subject_slug, test_slug, points, scoring, unit_ids in scores:
        maximum = max_score(SCORING.validate_python(scoring), unit_ids)
        shares[test_path(exam_slug, subject_slug, test_slug)].append(points / maximum)

    correct = func.avg(case((AttemptAnswer.correct.is_(True), 1.0), else_=0.0))
    topics = await db.execute(
        select(*by_subject, AttemptAnswer.topic, func.count(), correct)
        .join(submitted, AttemptAnswer.attempt_id == submitted.c.id)
        .group_by(*by_subject, AttemptAnswer.topic)
        .order_by(correct, *by_subject, AttemptAnswer.topic)
    )
    hardest = await db.execute(
        select(*by_test, AttemptAnswer.unit, func.count(), correct)
        .join(submitted, AttemptAnswer.attempt_id == submitted.c.id)
        .group_by(*by_test, AttemptAnswer.unit)
        .having(func.count() >= hardest_min_answers)
        .order_by(correct, *by_test, AttemptAnswer.unit)
        .limit(HARDEST)
    )

    return Report(
        first=first,
        last=last,
        sources=dict(sources),
        tests=[Share(t, len(v), fmean(v)) for t, v in sorted(shares.items())],
        topics=[Share(f"{e}/{s} {t}", n, float(v)) for e, s, t, n, v in topics],
        hardest=[
            Share(f"{test_path(e, s, t)} {u}", n, float(v))
            for e, s, t, u, n, v in hardest
        ],
        links=dict(sorted(links.items())),
    )


def render(report: Report) -> str:
    def percent(value: float | None) -> str:
        return "-" if value is None else f"{value:.0%}"

    def minutes(value: float | None) -> str:
        return "-" if value is None else f"{value:.0f} min"

    others = sorted(
        (s for s in report.sources if s != ALL),
        key=lambda s: (-report.sources[s].new_users, s),
    )
    order = [ALL, *others]
    columns = [report.sources[s] for s in order]
    rows = [
        ("", order),
        ("new users", [str(n.new_users) for n in columns]),
        ("active students", [str(n.active_students) for n in columns]),
        ("attempts started", [str(n.started) for n in columns]),
        ("attempts discarded", [str(n.discarded) for n in columns]),
        ("attempts submitted", [str(n.submitted) for n in columns]),
        ("completion rate", [percent(n.completion) for n in columns]),
        ("submitted by the deadline", [percent(n.deadline_share) for n in columns]),
        ("median duration", [minutes(n.median_minutes) for n in columns]),
        ("active on 2+ days", [str(n.returning_students) for n in columns]),
        ("outbound link opens", [str(n.link_opens) for n in columns]),
    ]
    label = max(len(name) for name, _ in rows)
    widths = [max(len(values[i]) for _, values in rows) for i in range(len(order))]
    lines = [f"Report {report.first} to {report.last} ({TIMEZONE.key})", ""]
    lines += [
        f"{name:<{label}}  "
        + "  ".join(v.rjust(w) for v, w in zip(values, widths, strict=True))
        for name, values in rows
    ]

    def section(title: str, shares: list[Share], unit: str) -> None:
        lines.extend(["", title])
        lines.extend(f"  {s.value:>4.0%}  {s.name} ({s.count} {unit})" for s in shares)
        if not shares:
            lines.append("  none")

    section("Average score per test", report.tests, "attempts")
    section("Correct answers per topic", report.topics, "answers")
    section("Questions with the fewest correct answers", report.hardest, "answers")
    lines.extend(["", "Outbound links"])
    lines.extend(f"  {count:>4}  {name}" for name, count in report.links.items())
    if not report.links:
        lines.append("  none")
    return "\n".join(lines)
