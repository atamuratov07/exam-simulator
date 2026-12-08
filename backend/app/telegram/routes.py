from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.auth.routes import Platform, SessionOut
from app.auth.service import Profile, log_in
from app.core.base import utcnow
from app.core.config import get_settings
from app.core.db import DB
from app.core.errors import AppError
from app.telegram.init_data import InvalidInitData, verify_init_data

router = APIRouter(prefix="/api")


class TelegramLoginIn(BaseModel):
    init_data: str = Field(max_length=4096)
    platform: Platform = None


@router.post("/auth/telegram")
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
