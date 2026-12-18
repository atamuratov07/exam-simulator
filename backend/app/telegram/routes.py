import hmac
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select

from app.auth.deps import CurrentUser
from app.auth.routes import Platform, SessionOut
from app.auth.service import Profile, find_user, log_in
from app.core.base import utcnow
from app.core.config import get_settings
from app.core.db import DB
from app.core.errors import AppError
from app.exams.models import Test
from app.exams.schemas import CHANNEL
from app.telegram import channels
from app.telegram.bot import language_for, start_reply
from app.telegram.channels import ChannelInfo
from app.telegram.init_data import InvalidInitData, verify_init_data

router = APIRouter()


class TelegramLoginIn(BaseModel):
    init_data: str = Field(max_length=4096)
    platform: Platform = None


@router.post("/api/auth/telegram")
async def telegram_login(body: TelegramLoginIn, db: DB) -> SessionOut:
    now = utcnow()
    bot_token = get_settings().bot_token.get_secret_value()
    try:
        login = verify_init_data(body.init_data, bot_token, now)
    except InvalidInitData as e:
        raise AppError(
            401, "invalid_init_data", "Telegram login data is invalid"
        ) from e

    user = login.user
    token = await log_in(
        db,
        provider="telegram",
        external_id=str(user.id),
        profile=Profile(
            first_name=user.first_name,
            last_name=user.last_name,
            username=user.username,
            language_code=user.language_code,
        ),
        start_param=login.start_param,
        platform=body.platform,
        now=now,
    )
    return SessionOut(token=token)


class GateOut(BaseModel):
    missing: list[str]


@router.get("/api/tests/{test_id}/channels")
async def test_channels(test_id: int, db: DB, user: CurrentUser) -> GateOut:
    gated = await db.scalar(select(Test.channels).where(Test.id == test_id))
    if gated is None:
        raise AppError(404, "not_found", "Test not found")
    return GateOut(missing=await channels.missing(db, user.id, gated) if gated else [])


@router.get("/api/channels/{channel}")
async def channel_info(channel: str, db: DB, _user: CurrentUser) -> ChannelInfo:
    # Only channels a test asks for, so the bot never looks up whatever it is sent.
    if not CHANNEL.fullmatch(channel) or not await channels.gated(db, channel):
        raise AppError(404, "not_found", "Channel not found")
    return await channels.info(channel, utcnow())


class Chat(BaseModel):
    id: int
    type: str


class Sender(BaseModel):
    id: int
    language_code: str | None = None


class Message(BaseModel):
    chat: Chat
    sender: Sender | None = Field(None, alias="from")
    text: str | None = None


class Update(BaseModel):
    message: Message | None = None


@router.post("/telegram/webhook", include_in_schema=False)
async def webhook(request: Request, db: DB) -> dict[str, Any]:
    secret = get_settings().webhook_secret.get_secret_value()
    given = request.headers.get("x-telegram-bot-api-secret-token", "")
    if not secret or not hmac.compare_digest(given.encode(), secret.encode()):
        raise AppError(403, "forbidden", "Wrong webhook secret")

    # Anything else Telegram sends gets an empty 200, so it isn't delivered again.
    try:
        message = Update.model_validate_json(await request.body()).message
    except ValidationError:
        return {}

    if (
        message is None
        or message.chat.type != "private"
        or message.sender is None
        or (message.text or "").split(" ")[0] != "/start"
    ):
        return {}

    user = await find_user(db, "telegram", str(message.sender.id))
    language = (
        user.language
        if user is not None and user.language is not None
        else language_for(message.sender.language_code)
    )
    # Telegram runs a method returned in the webhook's response: the reply needs no call.
    return start_reply(message.chat.id, language)
