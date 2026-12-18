import asyncio
import base64
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

import sentry_sdk
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.service import external_id
from app.exams.models import Test
from app.telegram import bot

log = logging.getLogger(__name__)

TIMEOUT = 3
JOINED = frozenset({"creator", "administrator", "member"})
INFO_LIFETIME = timedelta(hours=1)


class ChannelInfo(BaseModel):
    title: str | None
    photo: str | None  # a data URL


_info: dict[str, tuple[datetime, ChannelInfo]] = {}


async def missing(db: AsyncSession, user_id: int, channels: list[str]) -> list[str]:
    telegram_id = await external_id(db, user_id, "telegram")
    if telegram_id is None:
        return []
    joined = await asyncio.gather(*(is_member(c, telegram_id) for c in channels))
    return [c for c, ok in zip(channels, joined, strict=True) if not ok]


async def is_member(channel: str, telegram_id: str) -> bool:
    try:
        member = await bot.call(
            "getChatMember", {"chat_id": channel, "user_id": int(telegram_id)}, TIMEOUT
        )
        return member["status"] in JOINED or member.get("is_member") is True
    except Exception as e:
        # A gate that can't check lets the student in rather than locking everyone out.
        log.exception("membership check failed for %s", channel)
        sentry_sdk.capture_exception(e)
        return True


@dataclass(frozen=True)
class BotInChannel:
    title: str
    status: str


async def bot_in(channel: str) -> BotInChannel:
    me = await bot.call("getMe", {})
    chat = await bot.call("getChat", {"chat_id": channel})
    member = await bot.call("getChatMember", {"chat_id": channel, "user_id": me["id"]})
    return BotInChannel(title=chat.get("title", ""), status=member["status"])


async def gated(db: AsyncSession, channel: str) -> bool:
    used = select(Test.id).where(Test.channels.contains([channel])).limit(1)
    return await db.scalar(used) is not None


async def info(channel: str, now: datetime) -> ChannelInfo:
    cached = _info.get(channel)
    if cached is not None and now - cached[0] < INFO_LIFETIME:
        return cached[1]
    try:
        chat = await bot.call("getChat", {"chat_id": channel}, TIMEOUT)
        photo = chat.get("photo")
        picture = None
        if photo is not None:
            data = await bot.download(photo["small_file_id"], TIMEOUT)
            picture = "data:image/jpeg;base64," + base64.b64encode(data).decode()
        found = ChannelInfo(title=chat.get("title"), photo=picture)
    except Exception:
        log.exception("channel info failed for %s", channel)
        found = ChannelInfo(title=None, photo=None)
    _info[channel] = (now, found)
    return found
