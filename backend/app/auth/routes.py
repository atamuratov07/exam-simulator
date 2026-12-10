from typing import Annotated

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from app.auth.deps import CurrentUser
from app.auth.models import InterfaceLanguage
from app.auth.service import Profile, log_in, set_language
from app.core.base import utcnow
from app.core.config import get_settings
from app.core.db import DB
from app.core.errors import AppError

router = APIRouter(prefix="/api")

Platform = Annotated[str | None, Field(max_length=32)]


class SessionOut(BaseModel):
    token: str


class DevLoginIn(BaseModel):
    platform: Platform = None


class MeOut(BaseModel):
    id: int
    first_name: str
    language_code: str | None
    language: InterfaceLanguage | None


class LanguageIn(BaseModel):
    language: InterfaceLanguage


@router.post("/auth/dev")
async def dev_login(body: DevLoginIn, db: DB) -> SessionOut:
    # Always registered, so the OpenAPI schema is the same in every environment.
    if not get_settings().dev_fake_user:
        raise AppError(404, "not_found", "Not Found")

    token = await log_in(
        db,
        provider="dev",
        external_id="dev",
        profile=Profile(first_name="Dev", language_code="uz"),
        start_param=None,
        platform=body.platform,
        now=utcnow(),
    )
    return SessionOut(token=token)


@router.get("/me")
async def me(user: CurrentUser) -> MeOut:
    return MeOut(
        id=user.id,
        first_name=user.first_name,
        language_code=user.language_code,
        language=user.language,
    )


@router.put("/me/language", status_code=204)
async def choose_language(body: LanguageIn, db: DB, user: CurrentUser) -> Response:
    await set_language(db, user, body.language)
    return Response(status_code=204)
