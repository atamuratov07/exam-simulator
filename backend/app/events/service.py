from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.events.models import Event, EventName

type Property = str | int | float | bool | None


def record(
    db: AsyncSession,
    user_id: int,
    name: EventName,
    now: datetime,
    **properties: Property,
) -> None:
    db.add(Event(user_id=user_id, name=name, properties=properties, created_at=now))
