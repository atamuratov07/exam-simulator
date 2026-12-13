from fastapi import APIRouter

from app.attempts.routes import ERRORS
from app.auth.deps import CurrentUser
from app.core.base import utcnow
from app.core.db import DB
from app.grades import service

router = APIRouter(prefix="/api")


@router.get("/attempts/{attempt_id}/grade", responses=ERRORS)
async def get_grade(attempt_id: int, db: DB, user: CurrentUser) -> service.Grade:
    return await service.grade(db, user.id, attempt_id, utcnow())
