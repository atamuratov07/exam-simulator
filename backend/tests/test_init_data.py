from datetime import UTC, datetime, timedelta

import pytest

from app.telegram.init_data import InvalidInitData, verify_init_data
from tests.telegram import signed_init_data

TOKEN = "123456:test-token"
NOW = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)
USER = {"id": 777, "first_name": "Aziza", "language_code": "uz"}


def test_valid_init_data_gives_the_user_and_start_param() -> None:
    raw = signed_init_data(TOKEN, user=USER, auth_date=NOW, start_param="channel-a")

    login = verify_init_data(raw, TOKEN, NOW + timedelta(minutes=59))

    assert (login.user.id, login.user.first_name) == (777, "Aziza")
    assert login.start_param == "channel-a"


def tampered() -> str:
    raw = signed_init_data(TOKEN, user=USER, auth_date=NOW)
    return raw.replace("777", "778")


@pytest.mark.parametrize(
    ("raw", "token", "now"),
    [
        pytest.param(tampered(), TOKEN, NOW, id="tampered"),
        pytest.param(
            signed_init_data(TOKEN, user=USER, auth_date=NOW),
            "654321:other-bot",
            NOW,
            id="another bot",
        ),
        pytest.param(
            signed_init_data(TOKEN, user=USER, auth_date=NOW),
            TOKEN,
            NOW + timedelta(hours=1, seconds=1),
            id="expired",
        ),
        pytest.param("auth_date=1&user=%7B%7D", TOKEN, NOW, id="no hash"),
        pytest.param("not a query string", TOKEN, NOW, id="garbage"),
    ],
)
def test_invalid_init_data_is_rejected(raw: str, token: str, now: datetime) -> None:
    with pytest.raises(InvalidInitData):
        verify_init_data(raw, token, now)


def test_an_unset_bot_token_never_accepts_anything() -> None:
    raw = signed_init_data("", user=USER, auth_date=NOW)
    with pytest.raises(RuntimeError):
        verify_init_data(raw, "", NOW)
