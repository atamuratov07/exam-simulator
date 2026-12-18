import asyncio
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.attempts import service as attempts
from app.attempts.models import Attempt
from app.auth.models import Identity, User, UserSession
from app.auth.service import Profile, find_user, hash_token, log_in
from app.cli import Deleted, delete_user
from app.core.base import utcnow
from app.core.config import get_settings
from app.events.models import Event
from tests.conftest import TEST_BOT_TOKEN
from tests.telegram import signed_init_data
from tests.test_attempts import open_gate

pytestmark = pytest.mark.anyio


async def telegram_login(
    client: AsyncClient, first_name: str, start_param: str | None = None
) -> str:
    init_data = signed_init_data(
        TEST_BOT_TOKEN,
        user={"id": 777, "first_name": first_name, "language_code": "uz"},
        auth_date=utcnow(),
        start_param=start_param,
    )
    response = await client.post(
        "/api/auth/telegram", json={"init_data": init_data, "platform": "ios"}
    )
    assert response.status_code == 200, response.text
    return response.json()["token"]


async def test_login_creates_the_user_once_and_keeps_the_first_source(
    client: AsyncClient, db: AsyncSession
) -> None:
    first = await telegram_login(client, "Aziza", start_param="channel-a")
    second = await telegram_login(client, "Aziza B", start_param="channel-b")

    user = (await db.scalars(select(User))).one()
    assert (user.first_name, user.start_param) == ("Aziza B", "channel-a")
    events = (await db.execute(select(Event.name, Event.properties))).all()
    assert sorted(name for name, _ in events) == [
        "app_opened",
        "app_opened",
        "user_created",
    ]
    assert {"start_param": "channel-a", "platform": "ios"} in [p for _, p in events]

    for token in (first, second):
        me = await client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
        assert me.json() == {
            "id": user.id,
            "first_name": "Aziza B",
            "language_code": "uz",
            "language": None,
        }

    headers = {"Authorization": f"Bearer {second}"}
    for language, status in [("ru", 204), ("en", 422)]:
        body = {"language": language}
        response = await client.put("/api/me/language", json=body, headers=headers)
        assert response.status_code == status
    assert (await client.get("/api/me", headers=headers)).json()["language"] == "ru"


async def test_requests_without_a_valid_session_get_401_with_a_code(
    client: AsyncClient, db: AsyncSession
) -> None:
    token = await telegram_login(client, "Aziza")
    session = await db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(token))
    )
    assert session is not None
    session.expires_at = utcnow() - timedelta(seconds=1)
    await db.commit()

    cases = {
        "not_authenticated": {},
        "session_expired": {"Authorization": f"Bearer {token}"},
    }
    for code, headers in cases.items():
        response = await client.get("/api/me", headers=headers)
        assert (response.status_code, response.json()["code"]) == (401, code)

    bad = await client.post("/api/auth/telegram", json={"init_data": "hash=00"})
    assert (bad.status_code, bad.json()["code"]) == (401, "invalid_init_data")
    missing = await client.post("/api/auth/telegram", json={})
    assert (missing.status_code, "detail" in missing.json()) == (422, True)


async def test_dev_login_exists_only_when_enabled(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    off = await client.post("/api/auth/dev", json={})
    assert (off.status_code, off.json()["code"]) == (404, "not_found")

    monkeypatch.setenv("DEV_FAKE_USER", "true")
    get_settings.cache_clear()
    on = await client.post("/api/auth/dev", json={})
    me = await client.get(
        "/api/me", headers={"Authorization": f"Bearer {on.json()['token']}"}
    )
    assert me.json()["first_name"] == "Dev"


async def test_two_first_logins_at_once_make_one_user(engine: AsyncEngine) -> None:
    async def first_launch() -> str:
        async with AsyncSession(engine, expire_on_commit=False) as db:
            return await log_in(
                db,
                provider="telegram",
                external_id="777",
                profile=Profile(first_name="Aziza"),
                start_param=None,
                platform=None,
                now=utcnow(),
            )

    await asyncio.gather(first_launch(), first_launch())

    async with AsyncSession(engine) as db:
        assert await db.scalar(select(func.count()).select_from(User)) == 1
        created = select(func.count()).where(Event.name == "user_created")
        assert await db.scalar(created) == 1


async def test_deleting_a_user_keeps_what_they_submitted_and_purging_keeps_nothing(
    db: AsyncSession, test_id: int
) -> None:
    async def student(external_id: str) -> int:
        await log_in(
            db,
            provider="telegram",
            external_id=external_id,
            profile=Profile(first_name="Aziza"),
            start_param=None,
            platform=None,
            now=utcnow(),
        )
        user = await find_user(db, "telegram", external_id)
        assert user is not None
        now = utcnow()
        done = (await attempts.start(db, user.id, test_id, now, open_gate)).attempt
        await attempts.submit(db, user.id, done.id, now)
        await attempts.start(db, user.id, test_id, now, open_gate)  # left open
        return user.id

    kept, purged = await student("1"), await student("2")

    assert await delete_user(db, "1", purge=False) == Deleted(kept, 1, 0)
    assert await delete_user(db, "2", purge=True) == Deleted(purged, 2, 5)
    assert await delete_user(db, "3", purge=False) is None

    for model in (User, Identity, UserSession):
        assert await db.scalar(select(func.count()).select_from(model)) == 0
    left = select(Attempt.user_id, Attempt.submitted_at.is_not(None))
    assert (await db.execute(left)).all() == [(None, True)]
    names = (await db.execute(select(Event.name, Event.user_id))).all()
    assert sorted(names) == sorted(
        [(name, None) for name in ("user_created", "app_opened", "attempt_started")]
        + [("attempt_started", None), ("attempt_submitted", None)]
    )
