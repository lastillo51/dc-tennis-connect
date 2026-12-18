"""Time-based lifecycle rules for tennis match invitations."""

from datetime import datetime, timedelta, timezone
from enum import StrEnum

from app.db.models import CommunityBooking, MatchRequest


INVITATION_LIFETIME = timedelta(days=7)
UNSCHEDULED_MATCH_LIFETIME = timedelta(days=7)


class MatchStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    EXPIRED = "expired"


ACTIVE_STATUSES = (
    MatchStatus.PENDING.value,
    MatchStatus.ACCEPTED.value,
)


def require_aware_datetime(value: datetime) -> None:
    """Reject ambiguous timestamps."""

    if value.utcoffset() is None:
        raise ValueError(
            "Timezone-aware datetime required"
        )


def determine_lifecycle_status(
    match: MatchRequest,
    booking: CommunityBooking | None,
    *,
    now: datetime,
) -> MatchStatus:
    """Determine the effective status without modifying records."""

    require_aware_datetime(now)

    status = MatchStatus(match.status)

    if status not in (
        MatchStatus.PENDING,
        MatchStatus.ACCEPTED,
    ):
        return status

    if match.booking_id is not None:
        if booking is None or booking.id != match.booking_id:
            raise ValueError(
                "Associated booking must be supplied"
            )

        if booking.status == "cancelled":
            return MatchStatus.CANCELLED

        if booking.status != "confirmed":
            raise ValueError(
                "Unexpected booking status"
            )

    elif booking is not None:
        raise ValueError(
            "Unexpected booking association"
        )

    if status == MatchStatus.PENDING:
        deadline = (
            match.created_at
            + INVITATION_LIFETIME
        )

        if booking is not None:
            deadline = min(
                deadline,
                booking.starts_at,
            )

        if now >= deadline:
            return MatchStatus.EXPIRED

        return MatchStatus.PENDING

    if booking is not None:
        if now >= booking.ends_at:
            return MatchStatus.COMPLETED

        return MatchStatus.ACCEPTED

    if match.responded_at is None:
        raise ValueError(
            "Accepted match has no response timestamp"
        )

    deadline = (
        match.responded_at
        + UNSCHEDULED_MATCH_LIFETIME
    )

    if now >= deadline:
        return MatchStatus.EXPIRED

    return MatchStatus.ACCEPTED


def apply_lifecycle_transition(
    match: MatchRequest,
    booking: CommunityBooking | None,
    *,
    now: datetime | None = None,
) -> bool:
    """Apply a time-based transition to a locked match record.

    The caller must manage the transaction and acquire
    the required player, match and booking locks.
    """

    if now is None:
        now = datetime.now(timezone.utc)

    target = determine_lifecycle_status(
        match,
        booking,
        now=now,
    )

    if target.value == match.status:
        return False

    if target == MatchStatus.COMPLETED:
        match.completed_at = now

    elif target == MatchStatus.EXPIRED:
        match.expired_at = now

    elif target == MatchStatus.CANCELLED:
        match.cancelled_at = now

    else:
        raise RuntimeError(
            "Unexpected lifecycle transition"
        )

    match.status = target.value
    match.updated_at = now

    return True