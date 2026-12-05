"""Persistent community tennis bookings."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
    literal_column,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class CommunityBooking(Base):
    """A player-owned voluntary community court booking."""

    __tablename__ = "community_bookings"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    court_unit_id: Mapped[int] = mapped_column(
        ForeignKey(
            "court_units.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    player_id: Mapped[int] = mapped_column(
        ForeignKey(
            "players.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    ends_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="confirmed",
        server_default="confirmed",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    court_unit: Mapped["CourtUnit"] = relationship(
        back_populates="bookings",
    )

    player: Mapped["Player"] = relationship(
        back_populates="bookings",
    )

    __table_args__ = (
        CheckConstraint(
            "ends_at > starts_at",
            name="ck_bookings_valid_time_range",
        ),
        CheckConstraint(
            "status IN ('confirmed', 'cancelled')",
            name="ck_bookings_valid_status",
        ),
        CheckConstraint(
            "(status = 'confirmed' AND cancelled_at IS NULL) "
            "OR "
            "(status = 'cancelled' AND cancelled_at IS NOT NULL)",
            name="ck_bookings_cancellation_state",
        ),
        ExcludeConstraint(
            ("court_unit_id", "="),
            (
                func.tstzrange(
                    literal_column("starts_at"),
                    literal_column("ends_at"),
                    literal_column("'[)'"),
                ),
                "&&",
            ),
            where=text("status = 'confirmed'"),
            using="gist",
            name="ex_bookings_no_court_overlap",
        ),
    )