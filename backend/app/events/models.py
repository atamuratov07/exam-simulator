from datetime import datetime
from typing import Any, Literal

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base import Base

EventName = Literal[
    "user_created",
    "app_opened",
    "attempt_started",
    "attempt_submitted",
    "attempt_discarded",
    "gate_shown",
    "review_opened",
    "link_opened",
]


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (Index("ix_events_name_created_at", "name", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[EventName] = mapped_column(String(32))
    properties: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
