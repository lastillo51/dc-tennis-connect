"""Unit tests for community scheduling business rules."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.api.services.scheduling_policy import (
    SchedulingPolicyError,
    generate_daily_slots,
    get_daily_schedule_bounds,
    validate_booking_start,
)


EASTERN = ZoneInfo("America/New_York")

NOW = datetime(
    2030, 1, 10, 12, 0,
    tzinfo=timezone.utc,
)


def local_start(hour, minute=0):
    return datetime(
        2030, 1, 11,
        hour, minute,
        tzinfo=EASTERN,
    )


@pytest.mark.parametrize(
    "hour, minute",
    [
        (5, 0),
        (5, 30),
        (12, 0),
        (12, 30),
        (19, 0),
    ],
)
def test_valid_booking_start(hour, minute):
    start, end = validate_booking_start(
        local_start(hour, minute),
        now=NOW,
    )

    assert end - start == timedelta(hours=1)
    assert start.tzinfo == timezone.utc


def test_booking_before_opening_rejected():
    with pytest.raises(
        SchedulingPolicyError,
        match="before 5:00 AM",
    ):
        validate_booking_start(
            local_start(4, 30),
            now=NOW,
        )


@pytest.mark.parametrize(
    "hour, minute",
    [
        (19, 30),
        (20, 0),
        (21, 0),
    ],
)
def test_booking_after_closing_rejected(hour, minute):
    with pytest.raises(
        SchedulingPolicyError,
        match="after 8:00 PM",
    ):
        validate_booking_start(
            local_start(hour, minute),
            now=NOW,
        )


@pytest.mark.parametrize("minute", [1, 15, 45, 59])
def test_invalid_booking_interval_rejected(minute):
    with pytest.raises(
        SchedulingPolicyError,
        match="30-minute interval",
    ):
        validate_booking_start(
            local_start(10, minute),
            now=NOW,
        )


def test_seconds_rejected():
    start = local_start(10).replace(second=1)

    with pytest.raises(
        SchedulingPolicyError,
        match="30-minute interval",
    ):
        validate_booking_start(start, now=NOW)


def test_microseconds_rejected():
    start = local_start(10).replace(microsecond=1)

    with pytest.raises(
        SchedulingPolicyError,
        match="30-minute interval",
    ):
        validate_booking_start(start, now=NOW)


def test_naive_datetime_rejected():
    start = datetime(2030, 1, 11, 10, 0)

    with pytest.raises(
        SchedulingPolicyError,
        match="Timezone-aware",
    ):
        validate_booking_start(start, now=NOW)


def test_past_booking_rejected():
    with pytest.raises(
        SchedulingPolicyError,
        match="future",
    ):
        validate_booking_start(
            NOW - timedelta(hours=1),
            now=NOW,
        )


def test_booking_at_current_time_rejected():
    with pytest.raises(
        SchedulingPolicyError,
        match="future",
    ):
        validate_booking_start(NOW, now=NOW)


def test_booking_beyond_advance_limit_rejected():
    with pytest.raises(
        SchedulingPolicyError,
        match="advance booking limit",
    ):
        validate_booking_start(
            NOW + timedelta(days=8),
            now=NOW,
        )


def test_booking_at_advance_limit_allowed():
    start = NOW + timedelta(days=7)

    actual_start, actual_end = validate_booking_start(
        start,
        now=NOW,
    )

    assert actual_start == start
    assert actual_end - actual_start == timedelta(hours=1)


def test_booking_crossing_local_midnight_rejected():
    with pytest.raises(
        SchedulingPolicyError,
        match="one local date",
    ):
        validate_booking_start(
            local_start(23, 30),
            now=NOW,
        )


@pytest.mark.parametrize(
    "schedule_date, opening_utc_hour",
    [
        (date(2030, 1, 11), 10),
        (date(2030, 7, 11), 9),
    ],
)
def test_seasonal_timezone_conversion(
    schedule_date,
    opening_utc_hour,
):
    opening, closing = get_daily_schedule_bounds(
        schedule_date
    )

    assert opening.hour == opening_utc_hour
    assert closing - opening == timedelta(hours=15)

    assert opening.astimezone(EASTERN).hour == 5
    assert closing.astimezone(EASTERN).hour == 20


@pytest.mark.parametrize(
    "schedule_date",
    [
        date(2030, 1, 11),
        date(2030, 7, 11),
        date(2030, 3, 10),
        date(2030, 11, 3),
    ],
)
def test_daily_slot_generation(schedule_date):
    slots = generate_daily_slots(schedule_date)

    assert len(slots) == 29

    assert slots[0].astimezone(EASTERN).hour == 5
    assert slots[-1].astimezone(EASTERN).hour == 19

    for first, second in zip(slots, slots[1:]):
        assert second - first == timedelta(minutes=30)