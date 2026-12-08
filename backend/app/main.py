from fastapi import FastAPI
from sqlalchemy import text

from app.core.db import DB
from app.core.errors import add_error_handlers
from app.core.logs import RequestLogMiddleware, configure_logging

configure_logging()

app = FastAPI(title="exam-simulator")
app.add_middleware(RequestLogMiddleware)
add_error_handlers(app)


@app.get("/api/health")
async def health(db: DB) -> dict[str, str]:
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}
