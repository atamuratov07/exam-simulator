import json
import logging
import re
import sys
import time
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import sentry_sdk
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID = re.compile(r"[A-Za-z0-9-]{1,64}")

log = logging.getLogger("app.request")


@dataclass
class RequestContext:
    request_id: str
    user_id: int | None = None


# Holds a mutable object, so a user id bound in a dependency that runs in a copied
# context (a sync dependency in the thread pool) still reaches the request's log line.
_request: ContextVar[RequestContext | None] = ContextVar("request", default=None)


def bind_user(user_id: int) -> None:
    context = _request.get()
    if context is not None:
        context.user_id = user_id
    sentry_sdk.set_user({"id": user_id})


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        context = _request.get()
        if context is not None:
            entry["request_id"] = context.request_id
            entry["user_id"] = context.user_id
        fields: dict[str, Any] = getattr(record, "fields", {})
        entry.update(fields)
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False, default=str)


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)

    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
    logging.getLogger("uvicorn.access").disabled = True


def configure_sentry(dsn: str, environment: str) -> None:
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "allowlist", "terms": ["user-agent"]}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "stack_frame_variables": False,
        },
    )


class RequestLogMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = Headers(scope=scope).get("x-request-id", "")
        context = RequestContext(
            incoming if REQUEST_ID.fullmatch(incoming) else uuid4().hex
        )
        token = _request.set(context)
        sentry_sdk.set_tag("request_id", context.request_id)
        started = time.perf_counter()
        status = 500
        response_started = False

        async def send_with_id(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status = message["status"]
                response_started = True
                MutableHeaders(scope=message).append("x-request-id", context.request_id)
            await send(message)

        error: Exception | None = None
        try:
            await self.app(scope, receive, send_with_id)
        except Exception as e:
            error = e
            if response_started:
                raise
            sentry_sdk.capture_exception(e)
            failure = JSONResponse(
                {"code": "internal_error", "message": "Internal server error"},
                status_code=500,
            )
            await failure(scope, receive, send_with_id)
        finally:
            log.log(
                logging.ERROR if error else logging.INFO,
                "request",
                exc_info=error,
                extra={
                    "fields": {
                        "method": scope["method"],
                        "path": scope["path"],
                        "status": status,
                        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    }
                },
            )
            _request.reset(token)
