import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.attempts import service
from app.attempts.models import Attempt, AttemptAnswer
from app.auth.models import Identity
from app.auth.service import Profile, log_in
from app.core.base import utcnow
from app.events.models import Event
from app.exams.models import Test
from app.telegram import bot, channels
from tests.test_exams_import import keys

pytestmark = pytest.mark.anyio

T0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
DEADLINE = T0 + timedelta(minutes=30)


async def open_gate(_channels: list[str]) -> list[str]:
    return []


async def student(db: AsyncSession, name: str) -> tuple[int, dict[str, str]]:
    token = await log_in(
        db,
        provider="dev",
        external_id=name,
        profile=Profile(first_name=name),
        start_param=None,
        platform=None,
        now=utcnow(),
    )
    user_id = await db.scalar(
        select(Identity.user_id).where(Identity.external_id == name)
    )
    assert user_id is not None
    return user_id, {"Authorization": f"Bearer {token}"}


async def events(db: AsyncSession, name: str) -> list[dict[str, Any]]:
    query = select(Event.properties).where(Event.name == name).order_by(Event.id)
    return list(await db.scalars(query))


async def test_attempt_hides_answers_until_submitted_and_grades_every_kind(
    client: AsyncClient, db: AsyncSession, test_id: int
) -> None:
    _, me = await student(db, "aziza")
    _, other = await student(db, "bobur")
    [listed] = (await client.get("/api/tests", headers=me)).json()
    assert (
        listed["id"],
        listed["question_count"],
        listed["exam"]["uz"],
        listed["source"],
    ) == (test_id, 8, "Namunaviy imtihon", "Exam Simulator")

    starts = await asyncio.gather(
        *(client.post(f"/api/tests/{test_id}/attempts", headers=me) for _ in range(2))
    )
    assert [r.status_code for r in starts] == [200, 200]
    started = starts[0].json()
    attempt = started["attempt"]
    assert starts[1].json()["attempt"]["id"] == attempt["id"]
    assert attempt["state"] == "open" and attempt["test"] == {
        "title": "Sample test",
        "subject": {"uz": "Geografiya", "ru": "География"},
        "source": "Exam Simulator",
        "language": "en",
        "duration_minutes": 30,
        "scoring": {"method": "per_item"},
    }
    url = f"/api/attempts/{attempt['id']}"
    questions = started["questions"]
    assert [q["slug"] for q in questions] == [f"q0{i}" for i in range(1, 9)]
    assert keys(questions).isdisjoint({"answer", "accept", "reject", "solution"})
    assert questions[1]["image"] == {
        "url": "/media/hash-0.webp",
        "width": 800,
        "height": 600,
    }
    assert questions[2]["group"] == "climate-belts"
    assert questions[6]["option_count"] == 3 and questions[6]["options"] is None
    assert questions[0]["unit"] == "q01"
    assert [p["unit"] for p in questions[4]["parts"]] == ["q05.a", "q05.b"]
    assert (await client.get(f"{url}/review", headers=me)).json()["code"] == (
        "attempt_open"
    )

    async def save(unit: str, value: str | None) -> int:
        body = {"unit": unit, "value": value}
        response = await client.put(f"{url}/answers", json=body, headers=me)
        return response.status_code

    for unit, value in [("q02", "E"), ("q99", "A"), ("q05", "48000")]:
        assert await save(unit, value) == 400
    assert await asyncio.gather(save("q04", "B"), save("q04", "D")) == [204, 204]
    for unit, value in [
        ("q01", "A"),
        ("q02", "C"),
        ("q03", "A"),
        ("q04", "D"),
        ("q05.a", "48 000 km2"),
        ("q05.a", "1:11 000 000"),  # overwritten below
        ("q05.b", "1 : 11000000"),
        ("q06.a", "19:30"),
        ("q06.b", "42° E"),
        ("q08.a", "III, I"),
        ("q07", "C"),
        ("q07", None),  # cleared again
    ]:
        assert await save(unit, value) == 204
    assert await save("q05.a", "48000 km²") == 204
    assert (await client.get(url, headers=me)).json()["answers"]["q05.a"] == (
        "48000 km²"
    )

    assert (await client.get(url, headers=other)).status_code == 404
    response = await client.put(
        f"{url}/answers", json={"unit": "q01", "value": "B"}, headers=other
    )
    assert response.json()["code"] == "attempt_not_found"

    submitted = (await client.post(f"{url}/submit", headers=me)).json()["attempt"]
    assert (submitted["state"], submitted["score"], submitted["max_score"]) == (
        "submitted",
        7,
        10,
    )
    again = (await client.post(f"{url}/submit", headers=me)).json()["attempt"]
    assert again["score"] == 7
    [mine] = (await client.get("/api/attempts", headers=me)).json()["attempts"]
    assert mine == submitted
    assert (await client.get("/api/attempts", headers=other)).json()["attempts"] == []
    assert (await save("q07", "C")) == 409
    assert (await client.delete(url, headers=me)).status_code == 409

    review = (await client.get(f"{url}/review", headers=me)).json()
    results = {r["unit"]: r for r in review["results"]}
    assert len(results) == 10
    assert results["q01"]["solution"] == "The Nile is about 6 650 km long."
    assert results["q05.a"]["expected"] == "48000 km²"
    assert results["q06.b"] | {"solution": None} == {
        "unit": "q06.b",
        "value": "42° E",
        "correct": False,
        "expected": "42°30' E",
        "solution": None,
    }
    assert results["q07"]["value"] is None
    assert review["attempt"]["score"] == 7
    assert review["topics"]["maps"]["uz"] == "Geografik xaritalar"
    assert (await client.get(f"{url}/review", headers=other)).status_code == 404

    rows = await db.scalar(
        select(func.count()).where(AttemptAnswer.attempt_id == attempt["id"])
    )
    assert rows == 10
    assert len(await events(db, "attempt_started")) == 1
    [done] = await events(db, "attempt_submitted")
    assert done["auto"] is False and (done["score"], done["max"]) == (7, 10)
    assert done["test"] == "example/geography/sample"
    assert len(await events(db, "review_opened")) == 1


async def test_deadline_accepts_saves_for_the_grace_period_then_submits_lazily(
    db: AsyncSession, test_id: int
) -> None:
    user_id, _ = await student(db, "aziza")

    first = (await service.start(db, user_id, test_id, T0, open_gate)).attempt
    assert first.deadline_at == DEADLINE
    in_grace, late = DEADLINE + timedelta(seconds=4), DEADLINE + timedelta(seconds=6)
    await service.save_answer(db, user_id, first.id, "q01", "A", in_grace)
    with pytest.raises(service.AttemptError) as raised:
        await service.save_answer(db, user_id, first.id, "q02", "B", late)
    assert raised.value.code == "attempt_submitted"
    assert (first.submitted_at, first.score) == (DEADLINE, 1)

    second = (
        await service.start(db, user_id, test_id, T0 + timedelta(hours=1), open_gate)
    ).attempt
    later = T0 + timedelta(days=2)
    third = (await service.start(db, user_id, test_id, later, open_gate)).attempt
    assert third.id not in {first.id, second.id}
    assert second.submitted_at == second.deadline_at
    listed = await service.list_attempts(db, user_id, later + timedelta(days=1))
    assert [a.attempt.id for a in listed] == [third.id, second.id, first.id]
    assert [a.max_score for a in listed] == [10, 10, 10]
    assert third.submitted_at == third.deadline_at

    submitted = await events(db, "attempt_submitted")
    assert [(e["auto"], e["seconds"], e["score"]) for e in submitted] == [
        (True, 1800, 1),
        (True, 1800, 0),
        (True, 1800, 0),
    ]
    open_attempts = await db.scalar(
        select(func.count()).where(Attempt.submitted_at.is_(None))
    )
    assert open_attempts == 0


async def test_discarding_deletes_an_open_attempt_so_the_test_starts_afresh(
    db: AsyncSession, test_id: int
) -> None:
    user_id, _ = await student(db, "aziza")
    first = (await service.start(db, user_id, test_id, T0, open_gate)).attempt
    await service.save_answer(db, user_id, first.id, "q01", "A", T0)

    await service.discard(db, user_id, first.id, T0)
    second = (await service.start(db, user_id, test_id, T0, open_gate)).attempt
    assert second.id != first.id
    assert await db.scalar(select(func.count()).select_from(AttemptAnswer)) == 0
    assert await events(db, "attempt_discarded") == [
        {"test": "example/geography/sample"}
    ]
    with pytest.raises(service.AttemptError) as raised:
        await service.discard(db, user_id, second.id, T0 + timedelta(days=1))
    assert raised.value.code == "attempt_submitted"


async def test_channels_gate_a_new_attempt_but_never_an_open_one(
    client: AsyncClient,
    db: AsyncSession,
    test_id: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gated = ["@first_channel", "@second_channel"]
    await db.execute(update(Test).where(Test.id == test_id).values(channels=gated))
    await db.commit()
    token = await log_in(
        db,
        provider="telegram",
        external_id="777",
        profile=Profile(first_name="Ann"),
        start_param=None,
        platform=None,
        now=utcnow(),
    )
    me = {"Authorization": f"Bearer {token}"}
    statuses = {"@first_channel": "member", "@second_channel": "left"}

    async def call(method: str, params: dict[str, Any], _timeout: float = 10) -> Any:
        if method == "getChat":
            return {"title": "First", "photo": {"small_file_id": "f1"}}
        assert (method, params["user_id"]) == ("getChatMember", 777)
        status = statuses[params["chat_id"]]
        if status == "unreachable":
            raise bot.BotApiError("getChatMember: Bad Request: chat not found")
        return {"status": status}

    async def download(_file_id: str, _timeout: float = 10) -> bytes:
        return b"jpeg"

    monkeypatch.setattr(bot, "call", call)
    monkeypatch.setattr(bot, "download", download)
    monkeypatch.setattr(channels, "_info", {})
    start = f"/api/tests/{test_id}/attempts"

    gate = await client.get(f"/api/tests/{test_id}/channels", headers=me)
    assert gate.json() == {"missing": ["@second_channel"]}
    info = await client.get("/api/channels/@first_channel", headers=me)
    assert info.json() == {"title": "First", "photo": "data:image/jpeg;base64,anBlZw=="}
    ungated = await client.get("/api/channels/@someone_else", headers=me)
    assert ungated.status_code == 404

    refused = await client.post(start, headers=me)
    assert (refused.status_code, refused.json()["code"]) == (403, "channels_required")
    assert await events(db, "gate_shown") == [
        {"test": "example/geography/sample", "channel": "@second_channel"}
    ]

    statuses["@second_channel"] = "unreachable"
    opened = await client.post(start, headers=me)
    assert opened.status_code == 200

    statuses["@first_channel"] = "left"
    resumed = await client.post(start, headers=me)
    assert resumed.json()["attempt"]["id"] == opened.json()["attempt"]["id"]
