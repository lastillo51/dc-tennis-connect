"""Shared personal scheduling conflict detection."""

from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import (
    CommunityBooking,
    MatchRequest,
)


def has_booking_conflict(
    db: Session,
    *,
    player_id: int,
    starts_at: datetime,
    ends_at: datetime,
    exclude_booking_id: int | None = None,
) -> bool:
    """Check overlapping confirmed personal bookings."""

    statement = select(
        CommunityBooking.id
    ).where(
        CommunityBooking.player_id == player_id,
        CommunityBooking.status == "confirmed",
        CommunityBooking.starts_at < ends_at,
        CommunityBooking.ends_at > starts_at,
    )

    if exclude_booking_id is not None:
        statement = statement.where(
            CommunityBooking.id != exclude_booking_id
        )

    return db.scalar(
        statement.limit(1)
    ) is not None


def has_match_conflict(
    db: Session,
    *,
    player_id: int,
    starts_at: datetime,
    ends_at: datetime,
    exclude_match_id: int | None = None,
) -> bool:
    """Check overlapping accepted match commitments."""

    statement = (
        select(MatchRequest.id)
        .join(
            CommunityBooking,
            CommunityBooking.id == MatchRequest.booking_id,
        )
        .where(
            or_(
                MatchRequest.sender_id == player_id,
                MatchRequest.recipient_id == player_id,
            ),
            MatchRequest.status == "accepted",
            CommunityBooking.status == "confirmed",
            CommunityBooking.starts_at < ends_at,
            CommunityBooking.ends_at > starts_at,
        )
    )

    if exclude_match_id is not None:
        statement = statement.where(
            MatchRequest.id != exclude_match_id
        )

    return db.scalar(
        statement.limit(1)
    ) is not None