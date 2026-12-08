import hashlib
import hmac
import json
from collections.abc import Mapping
from datetime import datetime
from urllib.parse import urlencode


def signed_init_data(
    bot_token: str,
    *,
    user: Mapping[str, object],
    auth_date: datetime,
    start_param: str | None = None,
) -> str:
    fields = {
        "auth_date": str(int(auth_date.timestamp())),
        "query_id": "AAE-invented",
        "user": json.dumps(user, separators=(",", ":"), ensure_ascii=False),
    }
    if start_param is not None:
        fields["start_param"] = start_param
    check_string = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)
