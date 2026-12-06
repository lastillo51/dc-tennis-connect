"""Centralized community scheduling business rules."""

from datetime import (
    date,
    datetime,
    time,
    timedelta,
    timezone,
)
from zoneinfo import ZoneInfo


SCHEDULING_TIMEZONE = ZoneInfo("America/New_York")

OPENING_TIME = time(5, 0)
CLOSING_TIME = time(20, 0)

BOOKING_DURATION = timedelta(minutes=60)
BOOKING_INTERVAL_MINUTES = 30
MAX_ADVANCE_DAYS = 7
MAX_FUTURE_BOOKINGS = 3


class SchedulingPolicyError(ValueError):
    """A booking violates the scheduling policy."""


def require_aware_datetime(
    value: datetime,
) -> datetime:
    """Reject timestamps without timezone information."""

    if (
        value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise SchedulingPolicyError(
            "Timezone-aware datetime required"
        )

    return value


def validate_booking_start(
    starts_at: datetime,
    *,
    now: datetime | None = None,
) -> tuple[datetime, datetime]:
    """Validate a booking and calculate its UTC time range."""

    starts_at = require_aware_datetime(starts_at)

    if now is None:
        now = datetime.now(timezone.utc)

    now = require_aware_datetime(now)

    start_utc = starts_at.astimezone(timezone.utc)
    now_utc = now.astimezone(timezone.utc)

    if start_utc <= now_utc:
        raise SchedulingPolicyError(
            "Booking must start in the future"
        )

    if start_utc > (
        now_utc + timedelta(days=MAX_ADVANCE_DAYS)
    ):
        raise SchedulingPolicyError(
            "Booking exceeds the advance booking limit"
        )

    end_utc = start_utc + BOOKING_DURATION

    local_start = start_utc.astimezone(
        SCHEDULING_TIMEZONE
    )

    local_end = end_utc.astimezone(
        SCHEDULING_TIMEZONE
    )

    if (
        local_start.minute
        % BOOKING_INTERVAL_MINUTES != 0
        or local_start.second != 0
        or local_start.microsecond != 0
    ):
        raise SchedulingPolicyError(
            "Booking must start on a 30-minute interval"
        )

    if local_start.date() != local_end.date():
        raise SchedulingPolicyError(
            "Booking must remain within one local date"
        )

    if local_start.time() < OPENING_TIME:
        raise SchedulingPolicyError(
            "Booking starts before 5:00 AM Eastern Time"
        )

    if local_end.time() > CLOSING_TIME:
        raise SchedulingPolicyError(
            "Booking ends after 8:00 PM Eastern Time"
        )

    return start_utc, end_utc


def get_daily_schedule_bounds(
    schedule_date: date,
) -> tuple[datetime, datetime]:
    """Return the standard daily scheduling window in UTC."""

    local_start = datetime.combine(
        schedule_date,
        OPENING_TIME,
        tzinfo=SCHEDULING_TIMEZONE,
    )

    local_end = datetime.combine(
        schedule_date,
        CLOSING_TIME,
        tzinfo=SCHEDULING_TIMEZONE,
    )

    return (
        local_start.astimezone(timezone.utc),
        local_end.astimezone(timezone.utc),
    )


def generate_daily_slots(
    schedule_date: date,
) -> list[datetime]:
    """Generate all permitted daily booking start times."""

    opening, closing = get_daily_schedule_bounds(
        schedule_date
    )

    slots = []
    current = opening

    while current + BOOKING_DURATION <= closing:
        slots.append(current)

        current += timedelta(
            minutes=BOOKING_INTERVAL_MINUTES
        )

    return slots