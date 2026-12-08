from fastapi import FastAPI
from sqlalchemy import text

from app.auth.routes import router as auth_router
from app.core.db import DB
from app.core.errors import add_error_handlers
from app.core.logs import RequestLogMiddleware, configure_logging
from app.telegram.routes import router as telegram_router

configure_logging()

app = FastAPI(title="exam-simulator")
app.add_middleware(RequestLogMiddleware)
add_error_handlers(app)

for router in (auth_router, telegram_router):
    app.include_router(router)


@app.get("/api/health")
async def health(db: DB) -> dict[str, str]:
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}
