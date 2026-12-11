import io
import json
import logging
from collections.abc import Iterator
from typing import Any

import pytest
import sentry_sdk
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport

from app.core.logs import (
    JsonFormatter,
    RequestLogMiddleware,
    bind_user,
    configure_sentry,
    log,
)


@pytest.fixture
def lines() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    level = log.level
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    yield stream
    log.removeHandler(handler)
    log.setLevel(level)


@pytest.fixture
def events() -> Iterator[list[dict[str, Any]]]:
    sent: list[dict[str, Any]] = []

    class Capture(Transport):
        def capture_envelope(self, envelope: Envelope) -> None:
            sent.extend(
                i.payload.json or {} for i in envelope.items if i.type == "event"
            )

    configure_sentry("https://key@sentry.invalid/1", "test")
    client = sentry_sdk.get_client()
    client.transport = Capture(client.options)
    yield sent
    client.close()
    sentry_sdk.get_global_scope().set_client(None)


def make_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestLogMiddleware)

    @app.get("/fails")
    def fails(token: str) -> None:  # sync: runs in the thread pool, in a copied context
        bind_user(42)
        raise RuntimeError("boom")

    @app.get("/ok")
    async def ok() -> dict[str, bool]:
        return {"ok": True}

    return app


@pytest.mark.anyio
async def test_one_line_per_request_with_ids_and_traceback(lines: io.StringIO) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=make_app()), base_url="http://test"
    ) as client:
        failed = await client.get(
            "/fails?token=secret", headers={"X-Request-ID": "abc-123"}
        )
        ok = await client.get("/ok", headers={"X-Request-ID": "bad id\n"})

    assert failed.status_code == 500
    assert failed.json()["code"] == "internal_error"
    assert failed.headers["x-request-id"] == "abc-123"

    error, success = (json.loads(line) for line in lines.getvalue().splitlines())
    assert error["level"] == "error"
    assert (error["request_id"], error["user_id"]) == ("abc-123", 42)
    assert (error["path"], error["status"]) == ("/fails", 500)
    assert "RuntimeError: boom" in error["exc"]
    assert "secret" not in lines.getvalue()

    assert success["status"] == 200
    assert success["user_id"] is None
    assert success["request_id"] == ok.headers["x-request-id"] != "bad id\n"


@pytest.mark.anyio
async def test_crash_reaches_sentry_without_request_data(
    events: list[dict[str, Any]],
) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=make_app()), base_url="http://test"
    ) as client:
        await client.get(
            "/fails?token=secret",
            headers={"X-Request-ID": "abc-123", "Authorization": "Bearer secret"},
        )
    sentry_sdk.flush()

    [event] = events
    assert event["user"] == {"id": 42}
    assert event["tags"]["request_id"] == "abc-123"
    assert "secret" not in json.dumps(event)
