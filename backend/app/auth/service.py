import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import Identity, InterfaceLanguage, Provider, User, UserSession
from app.events.service import record

SESSION_LENGTH = timedelta(hours=24)


@dataclass(frozen=True)
class Profile:
    first_name: str
    last_name: str | None = None
    username: str | None = None
    language_code: str | None = None


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def log_in(
    db: AsyncSession,
    *,
    provider: Provider,
    external_id: str,
    profile: Profile,
    start_param: str | None,
    platform: str | None,
    now: datetime,
) -> str:
    user = await find_user(db, provider, external_id)
    created = user is None
    if user is None:
        try:
            async with db.begin_nested():
                user = User(
                    first_name=profile.first_name,
                    start_param=start_param,
                    created_at=now,
                )
                db.add(user)
                await db.flush()
                db.add(
                    Identity(
                        provider=provider, external_id=external_id, user_id=user.id
                    )
                )
        except IntegrityError:
            # Two first launches at once: the other one created the user.
            user = await find_user(db, provider, external_id)
            assert user is not None
            created = False

    user.first_name = profile.first_name
    user.last_name = profile.last_name
    user.username = profile.username
    user.language_code = profile.language_code

    if created:
        record(
            db, user.id, "user_created", now, start_param=start_param, platform=platform
        )
    record(db, user.id, "app_opened", now, start_param=start_param, platform=platform)

    token = await _issue_session(db, user.id, now)
    await db.commit()
    return token


async def set_language(
    db: AsyncSession, user: User, language: InterfaceLanguage
) -> None:
    user.language = language
    await db.commit()


async def _issue_session(db: AsyncSession, user_id: int, now: datetime) -> str:
    await db.execute(
        delete(UserSession).where(
            UserSession.user_id == user_id, UserSession.expires_at <= now
        )
    )
    token = secrets.token_urlsafe(32)
    db.add(
        UserSession(
            token_hash=hash_token(token),
            user_id=user_id,
            expires_at=now + SESSION_LENGTH,
        )
    )
    return token


async def find_user(
    db: AsyncSession, provider: Provider, external_id: str
) -> User | None:
    return await db.scalar(
        select(User)
        .join(Identity, Identity.user_id == User.id)
        .where(Identity.provider == provider, Identity.external_id == external_id)
    )


async def external_id(db: AsyncSession, user_id: int, provider: Provider) -> str | None:
    return await db.scalar(
        select(Identity.external_id).where(
            Identity.user_id == user_id, Identity.provider == provider
        )
    )


async def user_for_token(db: AsyncSession, token: str, now: datetime) -> User | None:
    return await db.scalar(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.token_hash == hash_token(token), UserSession.expires_at > now
        )
    )
