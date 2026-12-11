from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.service import Profile, find_user, log_in, set_language
from app.core.config import get_settings

SECRET = {"X-Telegram-Bot-Api-Secret-Token": "test-secret"}


def update(text: str, *, chat_type: str = "private") -> Any:
    sender = {"id": 777, "is_bot": False, "first_name": "Ann", "language_code": "ru"}
    message = {
        "message_id": 1,
        "date": 0,
        "chat": {"id": 555, "type": chat_type},
        "from": sender,
        "text": text,
    }
    return {"update_id": 1, "message": message}


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("configured", "headers"),
    [
        ("test-secret", {"X-Telegram-Bot-Api-Secret-Token": "wrong"}),
        ("", {"X-Telegram-Bot-Api-Secret-Token": ""}),
    ],
)
async def test_webhook_refuses_without_its_secret(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    configured: str,
    headers: dict[str, str],
) -> None:
    monkeypatch.setenv("WEBHOOK_SECRET", configured)
    get_settings.cache_clear()

    response = await client.post(
        "/telegram/webhook", json=update("/start"), headers=headers
    )

    assert response.status_code == 403


@pytest.mark.anyio
async def test_start_opens_the_app_in_the_students_language(
    client: AsyncClient, db: AsyncSession
) -> None:
    reply = (
        await client.post("/telegram/webhook", json=update("/start"), headers=SECRET)
    ).json()
    assert reply["method"] == "sendMessage"
    assert reply["chat_id"] == 555
    [[button]] = reply["reply_markup"]["inline_keyboard"]
    assert button == {
        "text": "Открыть тесты",
        "web_app": {"url": "https://app.example/"},
    }

    # A language chosen in the app wins over Telegram's.
    await log_in(
        db,
        provider="telegram",
        external_id="777",
        profile=Profile(first_name="Ann", language_code="ru"),
        start_param=None,
        platform=None,
        now=datetime.now(UTC),
    )
    user = await find_user(db, "telegram", "777")
    assert user is not None
    await set_language(db, user, "uz")

    reply = (
        await client.post(
            "/telegram/webhook", json=update("/start source"), headers=SECRET
        )
    ).json()
    assert reply["reply_markup"]["inline_keyboard"][0][0]["text"] == "Testlarni ochish"


@pytest.mark.anyio
@pytest.mark.parametrize(
    "body",
    [
        update("hello"),
        update("/start", chat_type="group"),
        {"unexpected": True},
    ],
)
async def test_other_updates_get_an_empty_answer(
    client: AsyncClient, body: Any
) -> None:
    response = await client.post("/telegram/webhook", json=body, headers=SECRET)

    assert (response.status_code, response.json()) == (200, {})
