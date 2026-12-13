from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base import Base


class Calibration(Base):
    __tablename__ = "calibrations"
    __table_args__ = (
        CheckConstraint(
            "jsonb_array_length(counts) = jsonb_array_length(units) + 1",
            name="count_per_raw_score",
        ),
        CheckConstraint(
            "points IS NULL OR jsonb_array_length(points) = jsonb_array_length(counts)",
            name="points_per_raw_score",
        ),
    )

    test_id: Mapped[int] = mapped_column(
        ForeignKey("tests.id", ondelete="CASCADE"), primary_key=True
    )
    units: Mapped[list[str]] = mapped_column(JSONB)
    # Indexed by raw score: the students who got it, and its score once calibrated.
    counts: Mapped[list[int]] = mapped_column(JSONB)
    points: Mapped[list[float] | None] = mapped_column(JSONB(none_as_null=True))
