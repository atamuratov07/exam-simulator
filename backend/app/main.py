from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.attempts.routes import attempt_error
from app.attempts.routes import router as attempts_router
from app.attempts.service import AttemptError
from app.auth.routes import router as auth_router
from app.core.config import get_settings
from app.core.db import DB
from app.core.errors import add_error_handlers
from app.core.logs import RequestLogMiddleware, configure_logging, configure_sentry
from app.exams.routes import router as exams_router
from app.grades.routes import router as grades_router
from app.telegram.routes import router as telegram_router

configure_logging()
settings = get_settings()
if settings.sentry_dsn:
    configure_sentry(
        settings.sentry_dsn.get_secret_value(),
        "development" if settings.dev_fake_user else "production",
    )

app = FastAPI(title="exam-simulator")
app.add_middleware(RequestLogMiddleware)
add_error_handlers(app)
app.add_exception_handler(AttemptError, attempt_error)

for router in (
    auth_router,
    exams_router,
    attempts_router,
    grades_router,
    telegram_router,
):
    app.include_router(router)

# nginx serves media in production.
if get_settings().dev_fake_user:
    app.mount(
        "/media", StaticFiles(directory=get_settings().media_dir, check_dir=False)
    )


@app.get("/api/health")
async def health(db: DB) -> dict[str, str]:
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}
