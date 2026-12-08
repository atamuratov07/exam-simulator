from datetime import date, datetime

from app.core.config import TIMEZONE


def local_day(moment: datetime) -> date:
    return moment.astimezone(TIMEZONE).date()
