from typing import Any

import httpx

from app.auth.models import InterfaceLanguage
from app.core.config import get_settings

START_TEXT: dict[InterfaceLanguage, tuple[str, str]] = {
    "uz": (
        "Salom! Bu yerda testlarni haqiqiy imtihondagidek, vaqt bilan yechasiz.",
        "Testlarni ochish",
    ),
    "ru": (
        "Привет! Здесь можно решать тесты на время, как на настоящем экзамене.",
        "Открыть тесты",
    ),
}
MENU_BUTTON_TEXT = "Testlar"


class BotApiError(Exception):
    pass


def app_url() -> str:
    return get_settings().public_url.rstrip("/") + "/"


def language_for(language_code: str | None) -> InterfaceLanguage:
    return "ru" if (language_code or "").lower().startswith("ru") else "uz"


def start_reply(chat_id: int, language: InterfaceLanguage) -> dict[str, Any]:
    text, button = START_TEXT[language]
    return {
        "method": "sendMessage",
        "chat_id": chat_id,
        "text": text,
        "reply_markup": {
            "inline_keyboard": [[{"text": button, "web_app": {"url": app_url()}}]]
        },
    }


async def call(method: str, params: dict[str, Any], timeout: float = 10) -> Any:
    token = get_settings().bot_token.get_secret_value()
    if not token:
        raise RuntimeError("BOT_TOKEN is not set")
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            f"https://api.telegram.org/bot{token}/{method}", json=params
        )
    body = response.json()
    if not body.get("ok"):
        raise BotApiError(f"{method}: {body.get('description')}")
    return body["result"]


async def download(file_id: str, timeout: float = 10) -> bytes:
    file = await call("getFile", {"file_id": file_id}, timeout)
    token = get_settings().bot_token.get_secret_value()
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.get(
            f"https://api.telegram.org/file/bot{token}/{file['file_path']}"
        )
    # Not raise_for_status: its message holds the URL, and the URL holds the token.
    if response.status_code != 200:
        raise BotApiError(f"file download: HTTP {response.status_code}")
    return response.content
