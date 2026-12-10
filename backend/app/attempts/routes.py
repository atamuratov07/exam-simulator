from datetime import datetime
from typing import Annotated, Any, Literal, assert_never

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.attempts import service
from app.attempts.schemas import (
    MAX_UNIT,
    Matching,
    Result,
    Shown,
    SingleChoice,
    Written,
)
from app.auth.deps import CurrentUser
from app.core.base import utcnow
from app.core.db import DB
from app.core.errors import error_response
from app.exams.images import media_url
from app.exams.schemas import MAX_ANSWER, Names


class AttemptErrorOut(BaseModel):
    code: service.ErrorCode
    message: str


ERRORS: dict[int | str, dict[str, Any]] = {
    status: {"model": AttemptErrorOut} for status in (404, 409)
}

router = APIRouter(prefix="/api")


class AttemptTest(BaseModel):
    title: str
    language: str
    duration_minutes: int


class SingleChoiceOut(BaseModel):
    kind: Literal["single_choice"]
    slug: str
    unit: str
    topic: str
    prompt: str | None
    image: str | None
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
    image: str | None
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
    image: str | None
    parts: list[PartOut]


type QuestionOut = Annotated[
    SingleChoiceOut | MatchingOut | WrittenOut, Field(discriminator="kind")
]


class AttemptOut(BaseModel):
    id: int
    test: AttemptTest
    started_at: datetime
    deadline_at: datetime
    now: datetime
    submitted_at: datetime | None
    seconds: int | None
    score: int | None
    max_score: int
    questions: list[QuestionOut]
    answers: dict[str, str]


class ReviewOut(BaseModel):
    attempt: AttemptOut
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


async def attempt_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, service.AttemptError)
    return error_response(status(exc.code), exc.code, exc.message)


def question_out(q: Shown) -> QuestionOut:
    image = None if q.image is None else media_url(q.image)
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


def attempt_out(view: service.AttemptView, now: datetime) -> AttemptOut:
    attempt, test = view.attempt, view.copy.test
    return AttemptOut(
        id=attempt.id,
        test=AttemptTest(
            title=test.title,
            language=test.language,
            duration_minutes=test.duration_minutes,
        ),
        started_at=attempt.started_at,
        deadline_at=attempt.deadline_at,
        now=now,
        submitted_at=attempt.submitted_at,
        seconds=view.seconds,
        score=attempt.score,
        max_score=view.max_score,
        questions=[question_out(q) for q in view.copy.questions],
        answers={
            unit: a.value for unit, a in view.answers.items() if a.value is not None
        },
    )


@router.post("/tests/{test_id}/attempts", responses=ERRORS)
async def start_attempt(test_id: int, db: DB, user: CurrentUser) -> AttemptOut:
    now = utcnow()
    return attempt_out(await service.start(db, user.id, test_id, now), now)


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
    now = utcnow()
    review = await service.review(db, user.id, attempt_id, now)
    return ReviewOut(
        attempt=attempt_out(review.view, now),
        topics=review.view.copy.topics,
        results=review.results,
    )
