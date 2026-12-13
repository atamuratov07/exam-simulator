from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.attempts.grading import is_correct
from app.attempts.models import Attempt, AttemptAnswer
from app.attempts.schemas import Answer, test_path
from app.attempts.service import copy_test, seconds_taken
from app.exams.models import Exam, Subject, Test
from app.exams.schemas import Published, Scale
from app.grades import rasch
from app.grades.models import Calibration

MIN_CALIBRATED = 100
MIN_ANSWERED = 0.5  # of the items
# Over this share right in under this share of the time limit: answers known in advance.
FAST_CORRECT = 0.8
FAST_TIME = 0.25

type Reason = Literal[
    "deleted_user", "retake", "changed_test", "unanswered", "too_fast", "odd_answers"
]
REASONS: dict[Reason, str] = {
    "deleted_user": "deleted user",
    "retake": "retake",
    "changed_test": "test changed since",
    "unanswered": "under half answered",
    "too_fast": "too fast",
    "odd_answers": "odd answers",
}


@dataclass(frozen=True)
class Flag:
    unit: str
    outfit: float
    correlation: float | None


@dataclass(frozen=True)
class Summary:
    test: str
    counted: int
    left_out: Counter[Reason]
    calibrated: bool
    graded: bool
    flags: list[Flag]


@dataclass(frozen=True)
class ExamScale:
    line: rasch.Line
    max: float


async def calibrate(db: AsyncSession) -> list[Summary]:
    rows = await db.execute(
        select(Test.id, Test.slug, Subject.slug, Exam.slug, Exam.scale, Exam.published)
        .join(Subject, Test.subject_id == Subject.id)
        .join(Exam, Subject.exam_id == Exam.id)
        .order_by(Exam.slug, Subject.slug, Test.slug)
    )
    summaries: list[Summary] = []
    for test_id, test, subject, exam, scale, published in rows.all():
        exam_scale = None
        if scale is not None and published is not None:
            exam_scale = exam_scale_of(
                Scale.model_validate(scale), Published.model_validate(published)
            )
        path = test_path(exam, subject, test)
        summaries.append(await calibrate_test(db, test_id, path, exam_scale))
    await db.commit()
    return summaries


def exam_scale_of(scale: Scale, published: Published) -> ExamScale:
    shares = {
        scale.grades[grade]: count / published.candidates
        for grade, count in published.at_least.items()
    }
    return ExamScale(rasch.candidates_line(shares), float(scale.max))


async def calibrate_test(
    db: AsyncSession, test_id: int, path: str, exam_scale: ExamScale | None
) -> Summary:
    copy = await copy_test(db, test_id)
    keys = {unit: key.answer for unit, key in copy.keys.items()}
    submitted = (Attempt.test_id == test_id, Attempt.submitted_at.is_not(None))
    attempts = await db.scalars(
        select(Attempt)
        .where(*submitted)
        .order_by(Attempt.started_at)
        .options(defer(Attempt.content, raiseload=True))
    )
    given: defaultdict[int, dict[str, str | None]] = defaultdict(dict)
    answers = await db.execute(
        select(AttemptAnswer.attempt_id, AttemptAnswer.unit, AttemptAnswer.value)
        .join(Attempt)
        .where(*submitted)
    )
    for attempt_id, unit, value in answers:
        given[attempt_id][unit] = value

    left_out = Counter[Reason]()
    seen: set[int] = set()
    responses: list[list[bool]] = []
    for attempt in attempts:
        values = given[attempt.id]
        row = [is_correct(key, values.get(unit)) for unit, key in keys.items()]
        reason = rule_out(attempt, seen, values, keys, row)
        if reason is None:
            responses.append(row)
        else:
            left_out[reason] += 1
        if attempt.user_id is not None:
            seen.add(attempt.user_id)

    estimate = None
    if len(responses) >= MIN_CALIBRATED:
        first = rasch.estimate(responses)
        fitting = [
            row
            for row, outfit in zip(responses, first.person_outfit, strict=True)
            if outfit <= rasch.DROP_PERSON_OUTFIT
        ]
        if dropped := len(responses) - len(fitting):
            left_out["odd_answers"] += dropped
        responses = fitting
        estimate = rasch.estimate(responses)

    scores = [sum(row) for row in responses]
    points = None
    if estimate is not None and exam_scale is not None:
        line = rasch.line_for_test(
            exam_scale.line, [estimate.theta_by_score[s] for s in scores]
        )
        points = [
            round(min(max(line.intercept + line.slope * theta, 0.0), exam_scale.max), 1)
            for theta in estimate.theta_by_score
        ]

    units = list(keys)
    per_score = Counter(scores)
    values = {
        "units": units,
        "counts": [per_score[s] for s in range(len(units) + 1)],
        "points": points,
    }
    await db.execute(
        insert(Calibration)
        .values(test_id=test_id, **values)
        .on_conflict_do_update(index_elements=["test_id"], set_=values)
    )

    flags: list[Flag] = []
    if estimate is not None:
        flags = [
            Flag(units[i], estimate.item_outfit[i], estimate.item_correlation[i])
            for i in estimate.flagged_items()
        ]
    return Summary(
        path, len(responses), left_out, estimate is not None, points is not None, flags
    )


def rule_out(
    attempt: Attempt,
    seen: set[int],
    values: Mapping[str, str | None],
    keys: Mapping[str, Answer],
    row: list[bool],
) -> Reason | None:
    if attempt.user_id is None:
        return "deleted_user"
    if attempt.user_id in seen:
        return "retake"
    if values.keys() != keys.keys():
        return "changed_test"
    answered = sum(1 for v in values.values() if v is not None and v.strip())
    if answered < MIN_ANSWERED * len(row):
        return "unanswered"

    seconds = seconds_taken(attempt)
    assert seconds is not None

    limit = (attempt.deadline_at - attempt.started_at).total_seconds()
    if sum(row) > FAST_CORRECT * len(row) and seconds < FAST_TIME * limit:
        return "too_fast"
    return None


def render(summaries: list[Summary]) -> str:
    lines: list[str] = []
    for s in summaries:
        state = (
            "graded"
            if s.graded
            else "calibrated"
            if s.calibrated
            else f"not calibrated, {MIN_CALIBRATED} needed"
        )
        line = f"{s.test}: {s.counted} counted, {state}"
        if s.left_out:
            reasons = ", ".join(f"{n} {REASONS[r]}" for r, n in s.left_out.items())
            line += f"; left out: {reasons}"
        lines.append(line)
        for flag in s.flags:
            correlation = (
                "none" if flag.correlation is None else f"{flag.correlation:.2f}"
            )
            lines.append(
                f"  flagged {flag.unit}: outfit {flag.outfit:.2f}, correlation {correlation}"
            )
    return "\n".join(lines) if lines else "no tests"
