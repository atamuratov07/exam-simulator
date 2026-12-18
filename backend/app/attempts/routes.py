from datetime import datetime
from functools import partial
from typing import Annotated, Any, Literal, assert_never

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.attempts import service
from app.attempts.models import Attempt
from app.attempts.schemas import (
    MAX_UNIT,
    Matching,
    Result,
    Shown,
    SingleChoice,
    TestCopy,
    Written,
)
from app.auth.deps import CurrentUser
from app.core.base import utcnow
from app.core.db import DB
from app.core.errors import error_response
from app.exams.images import media_url
from app.exams.schemas import MAX_ANSWER, Language, Names, PerItem, Scoring
from app.telegram import channels


class AttemptErrorOut(BaseModel):
    code: service.ErrorCode
    message: str


ERRORS: dict[int | str, dict[str, Any]] = {
    status: {"model": AttemptErrorOut} for status in (404, 409)
}

router = APIRouter(prefix="/api")


class PerItemOut(BaseModel):
    method: Literal["per_item"]


type ScoringOut = PerItemOut


class AttemptTest(BaseModel):
    title: str
    subject: Names
    source: str | None
    language: Language
    duration_minutes: int
    scoring: ScoringOut


class ImageOut(BaseModel):
    url: str
    width: int
    height: int


class SingleChoiceOut(BaseModel):
    kind: Literal["single_choice"]
    slug: str
    unit: str
    topic: str
    prompt: str | None
    image: ImageOut | None
    options: list[str] | None
    option_count: int


class MatchingOut(BaseModel):
    kind: Literal["matching"]
    slug: str
    unit: str
    topic: str
    group: str
    intro: str | None
    prompt: str
    image: ImageOut | None
    options: list[str] | None
    option_count: int


class PartOut(BaseModel):
    unit: str
    label: str
    prompt: str | None


class WrittenOut(BaseModel):
    kind: Literal["written"]
    slug: str
    topic: str
    prompt: str | None
    image: ImageOut | None
    parts: list[PartOut]


type QuestionOut = Annotated[
    SingleChoiceOut | MatchingOut | WrittenOut, Field(discriminator="kind")
]


class AttemptBase(BaseModel):
    id: int
    test_id: int | None
    test: AttemptTest
    started_at: datetime
    deadline_at: datetime


class OpenAttempt(AttemptBase):
    state: Literal["open"]


class SubmittedAttempt(AttemptBase):
    state: Literal["submitted"]
    submitted_at: datetime
    seconds: int
    score: int
    max_score: int


type AttemptState = Annotated[
    OpenAttempt | SubmittedAttempt, Field(discriminator="state")
]


class AttemptOut(BaseModel):
    attempt: AttemptState
    now: datetime
    questions: list[QuestionOut]
    answers: dict[str, str]


class AttemptListOut(BaseModel):
    now: datetime
    attempts: list[AttemptState]


class ReviewOut(BaseModel):
    attempt: SubmittedAttempt
    questions: list[QuestionOut]
    topics: dict[str, Names]
    results: list[Result]


class AnswerIn(BaseModel):
    unit: Annotated[str, Field(max_length=MAX_UNIT)]
    value: Annotated[str | None, Field(max_length=MAX_ANSWER)]


def status(code: service.ErrorCode) -> int:
    match code:
        case "test_not_found" | "attempt_not_found":
            return 404
        case "attempt_submitted" | "attempt_open":
            return 409
        case "bad_answer":
            return 400
        case "channels_required":
            return 403


async def attempt_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, service.AttemptError)
    return error_response(status(exc.code), exc.code, exc.message)


def question_out(q: Shown) -> QuestionOut:
    image = (
        None
        if q.image is None
        else ImageOut(
            url=media_url(q.image.hash), width=q.image.width, height=q.image.height
        )
    )
    match q:
        case SingleChoice():
            return SingleChoiceOut(
                kind=q.kind,
                slug=q.slug,
                unit=q.unit,
                topic=q.topic,
                prompt=q.prompt,
                image=image,
                options=q.options,
                option_count=q.option_count,
            )
        case Matching():
            return MatchingOut(
                kind=q.kind,
                slug=q.slug,
                unit=q.unit,
                topic=q.topic,
                group=q.group,
                intro=q.intro,
                prompt=q.prompt,
                image=image,
                options=q.options,
                option_count=q.option_count,
            )
        case Written():
            return WrittenOut(
                kind=q.kind,
                slug=q.slug,
                topic=q.topic,
                prompt=q.prompt,
                image=image,
                parts=[
                    PartOut(unit=p.unit, label=p.label, prompt=p.prompt)
                    for p in q.parts
                ],
            )
        case _:
            assert_never(q)


def scoring_out(scoring: Scoring) -> ScoringOut:
    match scoring:
        case PerItem():
            return PerItemOut(method=scoring.method)
        case _:
            assert_never(scoring)


def attempt_test(test: TestCopy) -> AttemptTest:
    return AttemptTest(
        title=test.title,
        subject=test.subject_name,
        source=test.source,
        language=test.language,
        duration_minutes=test.duration_minutes,
        scoring=scoring_out(test.scoring),
    )


def submitted_attempt(
    attempt: Attempt, test: TestCopy, max_score: int
) -> SubmittedAttempt:
    assert attempt.submitted_at is not None and attempt.score is not None
    seconds = service.seconds_taken(attempt)
    assert seconds is not None
    return SubmittedAttempt(
        state="submitted",
        id=attempt.id,
        test_id=attempt.test_id,
        test=attempt_test(test),
        started_at=attempt.started_at,
        deadline_at=attempt.deadline_at,
        submitted_at=attempt.submitted_at,
        seconds=seconds,
        score=attempt.score,
        max_score=max_score,
    )


def attempt_state(attempt: Attempt, test: TestCopy, max_score: int) -> AttemptState:
    if attempt.submitted_at is not None:
        return submitted_attempt(attempt, test, max_score)
    return OpenAttempt(
        state="open",
        id=attempt.id,
        test_id=attempt.test_id,
        test=attempt_test(test),
        started_at=attempt.started_at,
        deadline_at=attempt.deadline_at,
    )


def attempt_out(view: service.AttemptView, now: datetime) -> AttemptOut:
    return AttemptOut(
        attempt=attempt_state(view.attempt, view.copy.test, view.max_score),
        now=now,
        questions=[question_out(q) for q in view.copy.questions],
        answers={
            unit: a.value for unit, a in view.answers.items() if a.value is not None
        },
    )


@router.get("/attempts")
async def list_attempts(db: DB, user: CurrentUser) -> AttemptListOut:
    now = utcnow()
    listed = await service.list_attempts(db, user.id, now)
    return AttemptListOut(
        now=now,
        attempts=[attempt_state(a.attempt, a.test, a.max_score) for a in listed],
    )


@router.post(
    "/tests/{test_id}/attempts", responses=ERRORS | {403: {"model": AttemptErrorOut}}
)
async def start_attempt(test_id: int, db: DB, user: CurrentUser) -> AttemptOut:
    now = utcnow()
    gate = partial(channels.missing, db, user.id)
    return attempt_out(await service.start(db, user.id, test_id, now, gate), now)


@router.get("/attempts/{attempt_id}", responses=ERRORS)
async def get_attempt(attempt_id: int, db: DB, user: CurrentUser) -> AttemptOut:
    now = utcnow()
    return attempt_out(await service.get(db, user.id, attempt_id, now), now)


@router.put(
    "/attempts/{attempt_id}/answers",
    status_code=204,
    responses=ERRORS | {400: {"model": AttemptErrorOut}},
)
async def save_answer(
    attempt_id: int, body: AnswerIn, db: DB, user: CurrentUser
) -> Response:
    await service.save_answer(db, user.id, attempt_id, body.unit, body.value, utcnow())
    return Response(status_code=204)


@router.post("/attempts/{attempt_id}/submit", responses=ERRORS)
async def submit_attempt(attempt_id: int, db: DB, user: CurrentUser) -> AttemptOut:
    now = utcnow()
    return attempt_out(await service.submit(db, user.id, attempt_id, now), now)


@router.delete("/attempts/{attempt_id}", status_code=204, responses=ERRORS)
async def discard_attempt(attempt_id: int, db: DB, user: CurrentUser) -> Response:
    await service.discard(db, user.id, attempt_id, utcnow())
    return Response(status_code=204)


@router.get("/attempts/{attempt_id}/review", responses=ERRORS)
async def review_attempt(attempt_id: int, db: DB, user: CurrentUser) -> ReviewOut:
    review = await service.review(db, user.id, attempt_id, utcnow())
    view = review.view
    return ReviewOut(
        attempt=submitted_attempt(view.attempt, view.copy.test, view.max_score),
        questions=[question_out(q) for q in view.copy.questions],
        topics=view.copy.topics,
        results=review.results,
    )
