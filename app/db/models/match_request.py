"""Persistent invitations between registered tennis players."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MatchRequest(Base):
    """A tennis invitation between two registered players."""

    __tablename__ = "match_requests"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    sender_id: Mapped[int] = mapped_column(
        ForeignKey(
            "players.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    recipient_id: Mapped[int] = mapped_column(
        ForeignKey(
            "players.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    booking_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "community_bookings.id",
            ondelete="RESTRICT",
        ),
        nullable=True,
        index=True,
    )

    playing_preference: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    message: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    expired_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "sender_id <> recipient_id",
            name="ck_match_requests_distinct_players",
        ),
        CheckConstraint(
            "playing_preference IN "
            "('singles', 'doubles', 'practice', 'any')",
            name="ck_match_requests_preference",
        ),
        CheckConstraint(
            "status IN "
            "('pending', 'accepted', 'declined', "
            "'cancelled', 'completed', 'expired')",
            name="ck_match_requests_status",
        ),
        CheckConstraint(
            "("
            "status = 'pending' "
            "AND responded_at IS NULL "
            "AND cancelled_at IS NULL "
            "AND completed_at IS NULL "
            "AND expired_at IS NULL"
            ") OR ("
            "status IN ('accepted', 'declined') "
            "AND responded_at IS NOT NULL "
            "AND cancelled_at IS NULL "
            "AND completed_at IS NULL "
            "AND expired_at IS NULL"
            ") OR ("
            "status = 'cancelled' "
            "AND cancelled_at IS NOT NULL "
            "AND completed_at IS NULL "
            "AND expired_at IS NULL"
            ") OR ("
            "status = 'completed' "
            "AND responded_at IS NOT NULL "
            "AND booking_id IS NOT NULL "
            "AND completed_at IS NOT NULL "
            "AND cancelled_at IS NULL "
            "AND expired_at IS NULL"
            ") OR ("
            "status = 'expired' "
            "AND expired_at IS NOT NULL "
            "AND cancelled_at IS NULL "
            "AND completed_at IS NULL"
            ")",
            name="ck_match_requests_state_timestamps",
        ),
        CheckConstraint(
            "responded_at IS NULL "
            "OR responded_at >= created_at",
            name="ck_match_requests_response_time",
        ),
        CheckConstraint(
            "cancelled_at IS NULL "
            "OR cancelled_at >= created_at",
            name="ck_match_requests_cancel_time",
        ),
        CheckConstraint(
            "cancelled_at IS NULL "
            "OR responded_at IS NULL "
            "OR cancelled_at >= responded_at",
            name="ck_match_requests_event_order",
        ),
        CheckConstraint(
            "completed_at IS NULL "
            "OR completed_at >= created_at",
            name="ck_match_requests_completion_time",
        ),
        CheckConstraint(
            "completed_at IS NULL "
            "OR responded_at IS NULL "
            "OR completed_at >= responded_at",
            name="ck_match_requests_completion_order",
        ),
        CheckConstraint(
            "expired_at IS NULL "
            "OR expired_at >= created_at",
            name="ck_match_requests_expiration_time",
        ),
        CheckConstraint(
            "expired_at IS NULL "
            "OR responded_at IS NULL "
            "OR expired_at >= responded_at",
            name="ck_match_requests_expiration_order",
        ),
        Index(
            "uq_match_requests_active_pair",
            func.least(sender_id, recipient_id),
            func.greatest(sender_id, recipient_id),
            unique=True,
            postgresql_where=text(
                "status IN ('pending', 'accepted')"
            ),
        ),
        Index(
            "uq_match_requests_active_booking",
            booking_id,
            unique=True,
            postgresql_where=text(
                "booking_id IS NOT NULL "
                "AND status IN ('pending', 'accepted')"
            ),
        ),
    )