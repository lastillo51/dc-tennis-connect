"""Shared fictional scheduling fixtures."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    Player,
)


EASTERN = ZoneInfo("America/New_York")


def build_scheduling_data(session):
    """Create fictional scheduling records."""

    identifier = uuid4().hex

    court = Court(
        name=f"Scheduling Test Court {identifier[:8]}",
        address="Fictional Address, Washington, DC",
        number_of_courts=2,
        public_access=True,
        availability_status="unknown",
        reservation_required=None,
    )

    session.add(court)
    session.flush()

    units = [
        CourtUnit(
            court_id=court.id,
            unit_number=number,
            enabled=True,
        )
        for number in (1, 2)
    ]

    players = [
        Player(
            email=(
                f"scheduling-{identifier}-"
                f"{number}@example.test"
            ),
            password_hash="fictional-test-placeholder",
            display_name=f"Scheduling Player {number}",
            is_active=True,
        )
        for number in (1, 2)
    ]

    session.add_all([*units, *players])
    session.flush()

    now = datetime.now(timezone.utc)

    tomorrow = (
        now.astimezone(EASTERN).date()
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
        "court_id": court.id,
        "unit_one_id": units[0].id,
        "unit_two_id": units[1].id,
        "player_one_id": players[0].id,
        "player_two_id": players[1].id,
        "starts_at": starts_at,
        "schedule_date": tomorrow,
        "now": now,
    }


@pytest.fixture
def scheduling_data(db_session):
    """Provide transaction-isolated scheduling records."""

    return build_scheduling_data(db_session)


def insert_test_booking(
    session,
    data,
    *,
    player_id=None,
    unit_id=None,
    starts_at=None,
    status="confirmed",
    cancelled_at=None,
):
    """Insert a fictional booking directly for test setup."""

    start = (
        starts_at
        if starts_at is not None
        else data["starts_at"]
    )

    booking = CommunityBooking(
        player_id=(
            player_id
            if player_id is not None
            else data["player_one_id"]
        ),
        court_unit_id=(
            unit_id
            if unit_id is not None
            else data["unit_one_id"]
        ),
        starts_at=start,
        ends_at=start + timedelta(hours=1),
        status=status,
        cancelled_at=cancelled_at,
    )

    session.add(booking)
    session.flush()

    return booking