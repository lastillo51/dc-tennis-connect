"""PostgreSQL integration tests for court-unit initialization."""

import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    Player,
)
from scripts.initialize_court_units import initialize_units


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL integration tests",
)


@pytest.fixture
def isolated_initializer_session(db_session):
    """Require an empty, dedicated test facility dataset."""

    existing = db_session.scalars(
        select(Court.id)
    ).all()

    assert existing == [], (
        "Initializer tests require an empty test court dataset"
    )

    return db_session


def make_court(
    session,
    *,
    count=3,
    status="unknown",
):
    """Create a fictional tennis facility."""

    court = Court(
        name=f"Fictional Unit Test Court {uuid4().hex[:8]}",
        address="Example Address, Washington, DC",
        number_of_courts=count,
        public_access=False,
        availability_status=status,
        reservation_required=None,
    )

    session.add(court)
    session.flush()

    return court


def get_units(session, court_id):
    """Return a facility's logical court units."""

    return session.scalars(
        select(CourtUnit)
        .where(CourtUnit.court_id == court_id)
        .order_by(CourtUnit.unit_number)
    ).all()


def test_dry_run_does_not_insert_units(
    isolated_initializer_session,
):
    session = isolated_initializer_session

    court = make_court(session, count=3)

    result = initialize_units(
        session,
        apply=False,
    )

    assert result["facilities"] == 1
    assert result["expected_units"] == 3
    assert result["missing_units"] == 3
    assert result["inserted"] == 0

    assert get_units(session, court.id) == []


def test_initializer_creates_expected_units(
    isolated_initializer_session,
):
    session = isolated_initializer_session

    court = make_court(session, count=4)

    result = initialize_units(
        session,
        apply=True,
    )

    assert result["inserted"] == 4

    units = get_units(session, court.id)

    assert [
        unit.unit_number for unit in units
    ] == [1, 2, 3, 4]

    assert all(unit.enabled for unit in units)


def test_repeated_initialization_is_idempotent(
    isolated_initializer_session,
):
    session = isolated_initializer_session

    court = make_court(session, count=3)

    first = initialize_units(session, apply=True)

    original_ids = [
        unit.id
        for unit in get_units(session, court.id)
    ]

    second = initialize_units(session, apply=True)

    assert first["inserted"] == 3
    assert second["inserted"] == 0
    assert second["existing_units"] == 3
    assert second["missing_units"] == 0

    assert [
        unit.id
        for unit in get_units(session, court.id)
    ] == original_ids


def test_initializer_creates_only_missing_units(
    isolated_initializer_session,
):
    session = isolated_initializer_session

    court = make_court(session, count=3)

    existing = CourtUnit(
        court_id=court.id,
        unit_number=1,
        enabled=False,
    )

    session.add(existing)
    session.flush()

    original_id = existing.id

    result = initialize_units(
        session,
        apply=True,
    )

    assert result["existing_units"] == 1
    assert result["inserted"] == 2

    units = get_units(session, court.id)

    assert [
        unit.unit_number for unit in units
    ] == [1, 2, 3]

    assert units[0].id == original_id
    assert units[0].enabled is False


def test_closed_facility_units_are_disabled(
    isolated_initializer_session,
):
    session = isolated_initializer_session

    court = make_court(
        session,
        count=2,
        status="closed",
    )

    result = initialize_units(
        session,
        apply=True,
    )

    assert result["inserted"] == 2
    assert result["disabled_new_units"] == 2

    units = get_units(session, court.id)

    assert len(units) == 2
    assert all(not unit.enabled for unit in units)


def test_conflicting_existing_unit_number_rejected(
    isolated_initializer_session,
):
    session = isolated_initializer_session

    court = make_court(session, count=2)

    session.add(
        CourtUnit(
            court_id=court.id,
            unit_number=3,
            enabled=True,
        )
    )

    session.flush()

    with pytest.raises(
        ValueError,
        match="Existing unit numbers exceed facility count",
    ):
        initialize_units(session, apply=True)

    units = get_units(session, court.id)

    assert len(units) == 1
    assert units[0].unit_number == 3


def test_closed_facility_with_enabled_unit_rejected(
    isolated_initializer_session,
):
    session = isolated_initializer_session

    court = make_court(
        session,
        count=2,
        status="closed",
    )

    session.add(
        CourtUnit(
            court_id=court.id,
            unit_number=1,
            enabled=True,
        )
    )

    session.flush()

    with pytest.raises(
        ValueError,
        match="Closed facility has enabled court units",
    ):
        initialize_units(session, apply=True)

    assert len(get_units(session, court.id)) == 1


def test_initializer_preserves_existing_booking(
    isolated_initializer_session,
):
    session = isolated_initializer_session

    court = make_court(session, count=2)

    unit = CourtUnit(
        court_id=court.id,
        unit_number=1,
        enabled=True,
    )

    player = Player(
        email=f"initializer-{uuid4().hex}@example.test",
        password_hash="fictional-test-placeholder",
        display_name="Fictional Initializer Player",
    )

    session.add_all([unit, player])
    session.flush()

    starts_at = (
        datetime.now(timezone.utc)
        + timedelta(days=1)
    )

    booking = CommunityBooking(
        court_unit_id=unit.id,
        player_id=player.id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=1),
        status="confirmed",
    )

    session.add(booking)
    session.flush()

    booking_id = booking.id
    unit_id = unit.id

    result = initialize_units(
        session,
        apply=True,
    )

    assert result["inserted"] == 1

    session.expire_all()

    stored = session.get(
        CommunityBooking,
        booking_id,
    )

    assert stored is not None
    assert stored.court_unit_id == unit_id
    assert stored.status == "confirmed"

    assert len(get_units(session, court.id)) == 2


def test_failed_initialization_rolls_back(
    isolated_initializer_session,
):
    session = isolated_initializer_session

    court = make_court(session, count=3)

    with pytest.raises(
        RuntimeError,
        match="Simulated initialization failure",
    ):
        with session.begin_nested():
            result = initialize_units(
                session,
                apply=True,
            )

            assert result["inserted"] == 3

            raise RuntimeError(
                "Simulated initialization failure"
            )

    assert get_units(session, court.id) == []


def test_invalid_batch_does_not_insert_partial_units(
    isolated_initializer_session,
):
    session = isolated_initializer_session

    valid_court = make_court(session, count=2)
    conflicting_court = make_court(session, count=1)

    session.add(
        CourtUnit(
            court_id=conflicting_court.id,
            unit_number=2,
            enabled=True,
        )
    )

    session.flush()

    with pytest.raises(
        ValueError,
        match="Existing unit numbers exceed facility count",
    ):
        initialize_units(session, apply=True)

    assert get_units(session, valid_court.id) == []