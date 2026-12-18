"""PostgreSQL integration tests for community bookings."""

import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    Player,
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL integration tests",
)

EASTERN = ZoneInfo("America/New_York")


@pytest.fixture
def booking_data(db_session):
    """Create fictional facilities, court units and players."""

    identifier = uuid4().hex

    court = Court(
        name=f"Fictional Scheduling Court {identifier[:8]}",
        address="Example Address, Washington, DC",
        number_of_courts=2,
        public_access=True,
        availability_status="unknown",
        reservation_required=None,
    )

    db_session.add(court)
    db_session.flush()

    unit_one = CourtUnit(
        court_id=court.id,
        unit_number=1,
        enabled=True,
    )

    unit_two = CourtUnit(
        court_id=court.id,
        unit_number=2,
        enabled=True,
    )

    player_one = Player(
        email=f"player-one-{identifier}@example.test",
        password_hash="fictional-test-placeholder",
        display_name="Fictional Player One",
    )

    player_two = Player(
        email=f"player-two-{identifier}@example.test",
        password_hash="fictional-test-placeholder",
        display_name="Fictional Player Two",
    )

    db_session.add_all([
        unit_one,
        unit_two,
        player_one,
        player_two,
    ])

    db_session.flush()

    tomorrow = (
        datetime.now(EASTERN).date()
        + timedelta(days=1)
    )

    starts_at = datetime(
        tomorrow.year,
        tomorrow.month,
        tomorrow.day,
        10,
        0,
        tzinfo=EASTERN,
    )

    return {
        "court": court,
        "unit_one": unit_one,
        "unit_two": unit_two,
        "player_one": player_one,
        "player_two": player_two,
        "starts_at": starts_at,
    }


def make_booking(
    data,
    *,
    unit=None,
    player=None,
    starts_at=None,
    ends_at=None,
    status="confirmed",
    cancelled_at=None,
):
    """Construct a fictional community booking."""

    unit = unit if unit is not None else data["unit_one"]
    player = player if player is not None else data["player_one"]

    starts_at = (
        starts_at
        if starts_at is not None
        else data["starts_at"]
    )

    ends_at = (
        ends_at
        if ends_at is not None
        else starts_at + timedelta(hours=1)
    )

    return CommunityBooking(
        court_unit_id=unit.id,
        player_id=player.id,
        starts_at=starts_at,
        ends_at=ends_at,
        status=status,
        cancelled_at=cancelled_at,
    )


def assert_constraint_error(
    db_session,
    booking,
    constraint_name,
):
    """Verify a specific database constraint rejects a booking."""

    with pytest.raises(IntegrityError) as exc_info:
        with db_session.begin_nested():
            db_session.add(booking)
            db_session.flush()

    assert (
        exc_info.value.orig.diag.constraint_name
        == constraint_name
    )


def test_valid_booking_persists(db_session, booking_data):
    booking = make_booking(booking_data)

    db_session.add(booking)
    db_session.flush()

    booking_id = booking.id

    db_session.expire_all()

    stored = db_session.get(
        CommunityBooking,
        booking_id,
    )

    assert stored is not None
    assert stored.status == "confirmed"
    assert stored.cancelled_at is None

    assert stored.player_id == booking_data["player_one"].id
    assert stored.court_unit_id == booking_data["unit_one"].id

    assert stored.ends_at - stored.starts_at == timedelta(hours=1)


def test_booking_relationships(db_session, booking_data):
    booking = make_booking(booking_data)

    db_session.add(booking)
    db_session.flush()

    assert booking.player.id == booking_data["player_one"].id
    assert booking.court_unit.id == booking_data["unit_one"].id
    assert booking.court_unit.court.id == booking_data["court"].id


def test_booking_timestamps_preserve_instants(
    db_session,
    booking_data,
):
    booking = make_booking(booking_data)

    db_session.add(booking)
    db_session.flush()
    db_session.refresh(booking)

    assert booking.starts_at.utcoffset() is not None
    assert booking.ends_at.utcoffset() is not None

    assert booking.starts_at == booking_data["starts_at"]


@pytest.mark.parametrize("minutes", [0, -30])
def test_invalid_time_range_rejected(
    db_session,
    booking_data,
    minutes,
):
    starts_at = booking_data["starts_at"]

    booking = make_booking(
        booking_data,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=minutes),
    )

    assert_constraint_error(
        db_session,
        booking,
        "ck_bookings_valid_time_range",
    )


def test_invalid_status_rejected(db_session, booking_data):
    """Invalid booking statuses must be rejected by PostgreSQL."""

    booking = make_booking(
        booking_data,
        status="invalid",
    )

    with pytest.raises(IntegrityError) as exc_info:
        with db_session.begin_nested():
            db_session.add(booking)
            db_session.flush()

    # PostgreSQL check-constraint violation.
    assert exc_info.value.orig.sqlstate == "23514"

    # An invalid status violates both constraints.
    assert exc_info.value.orig.diag.constraint_name in {
        "ck_bookings_valid_status",
        "ck_bookings_cancellation_state",
    }

    # Verify that the rejected booking was not persisted.
    bookings = db_session.scalars(
        select(CommunityBooking).where(
            CommunityBooking.court_unit_id
            == booking_data["unit_one"].id
        )
    ).all()

    assert bookings == []


def test_confirmed_booking_cannot_have_cancellation_timestamp(
    db_session,
    booking_data,
):
    booking = make_booking(
        booking_data,
        cancelled_at=datetime.now(timezone.utc),
    )

    assert_constraint_error(
        db_session,
        booking,
        "ck_bookings_cancellation_state",
    )


def test_cancelled_booking_requires_timestamp(
    db_session,
    booking_data,
):
    booking = make_booking(
        booking_data,
        status="cancelled",
    )

    assert_constraint_error(
        db_session,
        booking,
        "ck_bookings_cancellation_state",
    )


@pytest.mark.parametrize("offset", [-30, 0, 30])
def test_overlapping_bookings_rejected(
    db_session,
    booking_data,
    offset,
):
    first = make_booking(booking_data)

    db_session.add(first)
    db_session.flush()

    second = make_booking(
        booking_data,
        player=booking_data["player_two"],
        starts_at=(
            booking_data["starts_at"]
            + timedelta(minutes=offset)
        ),
    )

    assert_constraint_error(
        db_session,
        second,
        "ex_bookings_no_court_overlap",
    )

    bookings = db_session.scalars(
        select(CommunityBooking).where(
            CommunityBooking.court_unit_id
            == booking_data["unit_one"].id
        )
    ).all()

    assert len(bookings) == 1


def test_adjacent_bookings_are_allowed(
    db_session,
    booking_data,
):
    first = make_booking(booking_data)

    second = make_booking(
        booking_data,
        player=booking_data["player_two"],
        starts_at=first.ends_at,
    )

    db_session.add_all([first, second])
    db_session.flush()

    assert first.id != second.id
    assert first.ends_at == second.starts_at


def test_different_court_units_allow_same_time(
    db_session,
    booking_data,
):
    first = make_booking(booking_data)

    second = make_booking(
        booking_data,
        unit=booking_data["unit_two"],
        player=booking_data["player_two"],
    )

    db_session.add_all([first, second])
    db_session.flush()

    assert first.id != second.id
    assert first.court_unit_id != second.court_unit_id
    assert first.starts_at == second.starts_at


def test_cancelled_booking_releases_time_slot(
    db_session,
    booking_data,
):
    first = make_booking(booking_data)

    db_session.add(first)
    db_session.flush()

    first.status = "cancelled"
    first.cancelled_at = datetime.now(timezone.utc)

    db_session.flush()

    replacement = make_booking(
        booking_data,
        player=booking_data["player_two"],
    )

    db_session.add(replacement)
    db_session.flush()

    assert first.status == "cancelled"
    assert replacement.status == "confirmed"
    assert first.starts_at == replacement.starts_at


def test_failed_booking_transaction_rolls_back(
    db_session,
    booking_data,
):
    with pytest.raises(
        RuntimeError,
        match="Simulated booking failure",
    ):
        with db_session.begin_nested():
            booking = make_booking(booking_data)

            db_session.add(booking)
            db_session.flush()

            assert booking.id is not None

            raise RuntimeError("Simulated booking failure")

    bookings = db_session.scalars(
        select(CommunityBooking).where(
            CommunityBooking.court_unit_id
            == booking_data["unit_one"].id
        )
    ).all()

    assert bookings == []