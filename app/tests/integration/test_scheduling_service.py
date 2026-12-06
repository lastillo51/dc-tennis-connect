"""PostgreSQL integration tests for scheduling services."""

import os
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.api.services.scheduling_policy import (
    SchedulingPolicyError,
)
from app.api.services.scheduling_service import (
    SchedulingConflict,
    SchedulingForbidden,
    SchedulingNotFound,
    cancel_booking,
    create_booking,
    get_facility_schedule,
    list_court_units,
    list_player_bookings,
)
from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    Player,
)
from app.tests.fixtures.scheduling import (
    insert_test_booking,
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)


def book(session, data, **overrides):
    """Create a booking using the scheduling service."""

    arguments = {
        "player_id": data["player_one_id"],
        "court_unit_id": data["unit_one_id"],
        "starts_at": data["starts_at"],
        "now": data["now"],
    }

    arguments.update(overrides)

    return create_booking(session, **arguments)


def test_list_court_units(db_session, scheduling_data):
    data = scheduling_data

    units = list_court_units(
        db_session,
        data["court_id"],
    )

    assert len(units) == 2
    assert [unit.unit_number for unit in units] == [1, 2]
    assert all(unit.enabled for unit in units)


def test_unknown_facility_rejected(
    db_session,
    scheduling_data,
):
    with pytest.raises(SchedulingNotFound):
        list_court_units(db_session, -1)


def test_empty_daily_schedule(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    schedule = get_facility_schedule(
        db_session,
        data["court_id"],
        data["schedule_date"],
        now=data["now"],
    )

    assert len(schedule.units) == 2
    assert schedule.timezone == "America/New_York"

    for unit in schedule.units:
        assert unit.bookings == []
        assert len(unit.available_starts) == 29


def test_valid_booking_persists(
    db_session,
    scheduling_data,
):
    result = book(db_session, scheduling_data)

    stored = db_session.get(
        CommunityBooking,
        result.id,
    )

    assert stored is not None
    assert stored.status == "confirmed"

    assert (
        stored.player_id
        == scheduling_data["player_one_id"]
    )

    assert (
        stored.ends_at - stored.starts_at
        == timedelta(hours=1)
    )


def test_invalid_start_time_rejected(
    db_session,
    scheduling_data,
):
    with pytest.raises(
        SchedulingPolicyError,
        match="30-minute interval",
    ):
        book(
            db_session,
            scheduling_data,
            starts_at=(
                scheduling_data["starts_at"]
                + timedelta(minutes=15)
            ),
        )


def test_booking_requires_active_transaction(
    db_session,
    scheduling_data,
):
    db_session.commit()

    with pytest.raises(
        RuntimeError,
        match="active database transaction",
    ):
        book(db_session, scheduling_data)


def test_unknown_player_rejected(
    db_session,
    scheduling_data,
):
    with pytest.raises(SchedulingForbidden):
        book(
            db_session,
            scheduling_data,
            player_id=-1,
        )


def test_inactive_player_rejected(
    db_session,
    scheduling_data,
):
    player = db_session.get(
        Player,
        scheduling_data["player_one_id"],
    )

    player.is_active = False
    db_session.flush()

    with pytest.raises(SchedulingForbidden):
        book(db_session, scheduling_data)


def test_unknown_court_unit_rejected(
    db_session,
    scheduling_data,
):
    with pytest.raises(SchedulingNotFound):
        book(
            db_session,
            scheduling_data,
            court_unit_id=-1,
        )


def test_disabled_court_unit_rejected(
    db_session,
    scheduling_data,
):
    unit = db_session.get(
        CourtUnit,
        scheduling_data["unit_one_id"],
    )

    unit.enabled = False
    db_session.flush()

    with pytest.raises(
        SchedulingConflict,
        match="disabled",
    ):
        book(db_session, scheduling_data)


def test_closed_facility_rejected(
    db_session,
    scheduling_data,
):
    court = db_session.get(
        Court,
        scheduling_data["court_id"],
    )

    court.availability_status = "closed"
    db_session.flush()

    with pytest.raises(
        SchedulingConflict,
        match="closed",
    ):
        book(db_session, scheduling_data)


def test_closed_facility_has_no_available_slots(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    court = db_session.get(Court, data["court_id"])
    court.availability_status = "closed"

    db_session.flush()

    schedule = get_facility_schedule(
        db_session,
        data["court_id"],
        data["schedule_date"],
        now=data["now"],
    )

    assert all(
        not unit.enabled
        and unit.available_starts == []
        for unit in schedule.units
    )


def test_overlapping_court_booking_rejected(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    book(db_session, data)

    with pytest.raises(
        SchedulingConflict,
        match="Court unit already",
    ):
        book(
            db_session,
            data,
            player_id=data["player_two_id"],
            starts_at=(
                data["starts_at"]
                + timedelta(minutes=30)
            ),
        )


def test_overlapping_personal_booking_rejected(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    book(db_session, data)

    with pytest.raises(
        SchedulingConflict,
        match="Player already",
    ):
        book(
            db_session,
            data,
            court_unit_id=data["unit_two_id"],
        )


def test_adjacent_bookings_allowed(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    first = book(db_session, data)

    second = book(
        db_session,
        data,
        starts_at=(
            data["starts_at"]
            + timedelta(hours=1)
        ),
    )

    assert first.id != second.id
    assert first.ends_at == second.starts_at


def test_different_players_can_book_different_units(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    first = book(db_session, data)

    second = book(
        db_session,
        data,
        player_id=data["player_two_id"],
        court_unit_id=data["unit_two_id"],
    )

    assert first.id != second.id
    assert first.starts_at == second.starts_at


def test_fourth_future_booking_rejected(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    for offset in range(3):
        book(
            db_session,
            data,
            starts_at=(
                data["starts_at"]
                + timedelta(hours=offset)
            ),
        )

    with pytest.raises(
        SchedulingConflict,
        match="Maximum future booking limit",
    ):
        book(
            db_session,
            data,
            starts_at=(
                data["starts_at"]
                + timedelta(hours=3)
            ),
        )

    count = db_session.scalar(
        select(func.count())
        .select_from(CommunityBooking)
        .where(
            CommunityBooking.player_id
            == data["player_one_id"]
        )
    )

    assert count == 3


def test_cancelled_bookings_do_not_count_toward_limit(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    bookings = [
        book(
            db_session,
            data,
            starts_at=(
                data["starts_at"]
                + timedelta(hours=offset)
            ),
        )
        for offset in range(3)
    ]

    cancel_booking(
        db_session,
        player_id=data["player_one_id"],
        booking_id=bookings[0].id,
        now=data["now"],
    )

    replacement = book(
        db_session,
        data,
        starts_at=(
            data["starts_at"]
            + timedelta(hours=3)
        ),
    )

    assert replacement.status == "confirmed"


def test_past_bookings_do_not_count_toward_limit(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    for offset in range(1, 4):
        insert_test_booking(
            db_session,
            data,
            starts_at=(
                data["now"]
                - timedelta(days=offset)
            ),
        )

    result = book(db_session, data)

    assert result.status == "confirmed"


def test_player_can_cancel_owned_booking(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    booking = book(db_session, data)

    cancelled = cancel_booking(
        db_session,
        player_id=data["player_one_id"],
        booking_id=booking.id,
        now=data["now"],
    )

    assert cancelled.status == "cancelled"
    assert cancelled.cancelled_at is not None


def test_other_player_cannot_cancel_booking(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    booking = book(db_session, data)

    with pytest.raises(SchedulingForbidden):
        cancel_booking(
            db_session,
            player_id=data["player_two_id"],
            booking_id=booking.id,
            now=data["now"],
        )

    stored = db_session.get(
        CommunityBooking,
        booking.id,
    )

    assert stored.status == "confirmed"


def test_started_booking_cannot_be_cancelled(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    booking = insert_test_booking(
        db_session,
        data,
        starts_at=(
            data["now"] - timedelta(minutes=30)
        ),
    )

    with pytest.raises(
        SchedulingConflict,
        match="already started",
    ):
        cancel_booking(
            db_session,
            player_id=data["player_one_id"],
            booking_id=booking.id,
            now=data["now"],
        )


def test_repeated_cancellation_is_idempotent(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    booking = book(db_session, data)

    first = cancel_booking(
        db_session,
        player_id=data["player_one_id"],
        booking_id=booking.id,
        now=data["now"],
    )

    second = cancel_booking(
        db_session,
        player_id=data["player_one_id"],
        booking_id=booking.id,
        now=data["now"] + timedelta(minutes=1),
    )

    assert first.id == second.id
    assert first.cancelled_at == second.cancelled_at


def test_cancellation_releases_slot(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    first = book(db_session, data)

    cancel_booking(
        db_session,
        player_id=data["player_one_id"],
        booking_id=first.id,
        now=data["now"],
    )

    replacement = book(
        db_session,
        data,
        player_id=data["player_two_id"],
    )

    assert replacement.status == "confirmed"
    assert replacement.starts_at == first.starts_at


def test_player_bookings_are_isolated(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    first = book(db_session, data)

    book(
        db_session,
        data,
        player_id=data["player_two_id"],
        court_unit_id=data["unit_two_id"],
    )

    bookings = list_player_bookings(
        db_session,
        player_id=data["player_one_id"],
    )

    assert [booking.id for booking in bookings] == [
        first.id
    ]


def test_schedule_excludes_overlapping_slots(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    book(db_session, data)

    schedule = get_facility_schedule(
        db_session,
        data["court_id"],
        data["schedule_date"],
        now=data["now"],
    )

    unit = schedule.units[0]

    assert len(unit.bookings) == 1
    assert len(unit.available_starts) == 26

    for offset in (-30, 0, 30):
        blocked_start = (
            data["starts_at"]
            + timedelta(minutes=offset)
        )

        assert blocked_start not in unit.available_starts

    assert len(schedule.units[1].available_starts) == 29


def test_public_schedule_excludes_player_information(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    book(db_session, data)

    schedule = get_facility_schedule(
        db_session,
        data["court_id"],
        data["schedule_date"],
        now=data["now"],
    )

    entry = schedule.units[0].bookings[0]

    assert set(entry.model_dump()) == {
        "court_unit_id",
        "starts_at",
        "ends_at",
    }


def test_cancelled_bookings_excluded_from_schedule(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    booking = book(db_session, data)

    cancel_booking(
        db_session,
        player_id=data["player_one_id"],
        booking_id=booking.id,
        now=data["now"],
    )

    schedule = get_facility_schedule(
        db_session,
        data["court_id"],
        data["schedule_date"],
        now=data["now"],
    )

    assert schedule.units[0].bookings == []
    assert len(schedule.units[0].available_starts) == 29


def test_booking_transaction_rolls_back(
    db_session,
    scheduling_data,
):
    data = scheduling_data

    with pytest.raises(
        RuntimeError,
        match="Simulated transaction failure",
    ):
        with db_session.begin_nested():
            book(db_session, data)

            raise RuntimeError(
                "Simulated transaction failure"
            )

    count = db_session.scalar(
        select(func.count())
        .select_from(CommunityBooking)
        .where(
            CommunityBooking.player_id
            == data["player_one_id"]
        )
    )

    assert count == 0