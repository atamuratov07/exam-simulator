from fastapi import APIRouter

from app.auth.deps import CurrentUser
from app.core.db import DB
from app.exams import service
from app.exams.service import TestSummary

router = APIRouter(prefix="/api")


@router.get("/tests")
async def list_tests(db: DB, _user: CurrentUser) -> list[TestSummary]:
    return await service.list_tests(db)
