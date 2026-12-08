import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from urllib.parse import parse_qsl

from pydantic import BaseModel, Field, ValidationError

MAX_AGE = timedelta(hours=1)


class InvalidInitData(Exception):
    pass


class TelegramUser(BaseModel):
    id: int
    first_name: Annotated[str, Field(max_length=64)]
    last_name: Annotated[str | None, Field(max_length=64)] = None
    username: Annotated[str | None, Field(max_length=64)] = None
    language_code: Annotated[str | None, Field(max_length=16)] = None


@dataclass(frozen=True)
class TelegramLogin:
    user: TelegramUser
    start_param: str | None


def verify_init_data(raw: str, bot_token: str, now: datetime) -> TelegramLogin:
    if not bot_token:
        raise RuntimeError("BOT_TOKEN is not set")

    try:
        pairs = parse_qsl(raw, keep_blank_values=True, strict_parsing=True)
    except ValueError as e:
        raise InvalidInitData("not a query string") from e
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise InvalidInitData("repeated field")

    received = fields.pop("hash", "")
    check_string = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(received, expected):
        raise InvalidInitData("bad signature")

    try:
        auth_date = datetime.fromtimestamp(int(fields["auth_date"]), UTC)
        user = TelegramUser.model_validate(json.loads(fields["user"]))
    except (KeyError, ValueError, ValidationError) as e:
        raise InvalidInitData("missing or malformed field") from e
    if now - auth_date > MAX_AGE:
        raise InvalidInitData("expired")

    start_param = fields.get("start_param") or None
    if start_param is not None and len(start_param) > 512:
        raise InvalidInitData("start_param too long")
    return TelegramLogin(user=user, start_param=start_param)
