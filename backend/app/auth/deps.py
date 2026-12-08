from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.models import User
from app.auth.service import user_for_token
from app.core.base import utcnow
from app.core.db import DB
from app.core.errors import AppError
from app.core.logs import bind_user

bearer = HTTPBearer(auto_error=False)


async def current_user(
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise AppError(401, "not_authenticated", "Log in first")
    user = await user_for_token(db, credentials.credentials, utcnow())
    if user is None:
        raise AppError(401, "session_expired", "The session has expired; log in again")
    bind_user(user.id)
    return user


CurrentUser = Annotated[User, Depends(current_user)]
