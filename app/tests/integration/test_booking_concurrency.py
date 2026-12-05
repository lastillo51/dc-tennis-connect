"""Concurrent PostgreSQL booking conflict tests."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier, Event
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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
def concurrent_booking_data(test_engine):
    """Create committed fictional records for independent sessions."""

    assert test_engine.url.database == "dc_tennis_test"

    with test_engine.connect() as connection:
        database = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        assert database == "dc_tennis_test"

    identifier = uuid4().hex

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

    with Session(test_engine) as session:
        with session.begin():
            court = Court(
                name=f"Concurrent Test Court {identifier[:8]}",
                address="Fictional Address, Washington, DC",
                number_of_courts=1,
                public_access=True,
                availability_status="unknown",
                reservation_required=None,
            )

            session.add(court)
            session.flush()

            unit = CourtUnit(
                court_id=court.id,
                unit_number=1,
                enabled=True,
            )

            players = [
                Player(
                    email=(
                        f"concurrent-{identifier}-"
                        f"{index}@example.test"
                    ),
                    password_hash="fictional-test-placeholder",
                    display_name=f"Concurrent Player {index}",
                )
                for index in (1, 2)
            ]

            session.add_all([unit, *players])
            session.flush()

            court_id = court.id
            unit_id = unit.id
            player_ids = [
                player.id for player in players
            ]

    try:
        yield {
            "court_id": court_id,
            "unit_id": unit_id,
            "player_ids": player_ids,
            "starts_at": starts_at,
        }

    finally:
        # Remove only the committed fictional test records.
        with Session(test_engine) as session:
            with session.begin():
                session.execute(
                    delete(CommunityBooking).where(
                        CommunityBooking.court_unit_id
                        == unit_id
                    )
                )

                session.execute(
                    delete(CourtUnit).where(
                        CourtUnit.id == unit_id
                    )
                )

                session.execute(
                    delete(Player).where(
                        Player.id.in_(player_ids)
                    )
                )

                session.execute(
                    delete(Court).where(
                        Court.id == court_id
                    )
                )


def test_concurrent_overlapping_bookings(
    test_engine,
    concurrent_booking_data,
):
    """Only one overlapping booking may commit."""

    data = concurrent_booking_data

    barrier = Barrier(2, timeout=10)
    first_inserted = Event()
    second_ready = Event()

    def attempt_booking(player_id, first):
        try:
            with Session(test_engine) as session:
                with session.begin():
                    session.execute(
                        text("SET LOCAL lock_timeout = '5s'")
                    )

                    session.execute(
                        text("SET LOCAL statement_timeout = '10s'")
                    )

                    booking = CommunityBooking(
                        court_unit_id=data["unit_id"],
                        player_id=player_id,
                        starts_at=data["starts_at"],
                        ends_at=(
                            data["starts_at"]
                            + timedelta(hours=1)
                        ),
                        status="confirmed",
                    )

                    session.add(booking)

                    # Both transactions must be active.
                    barrier.wait()

                    if first:
                        session.flush()
                        first_inserted.set()

                        if not second_ready.wait(timeout=5):
                            raise RuntimeError(
                                "Second transaction not ready"
                            )
                    else:
                        if not first_inserted.wait(timeout=5):
                            raise RuntimeError(
                                "First insert did not complete"
                            )

                        second_ready.set()
                        session.flush()

            return "committed"

        except IntegrityError as exc:
            assert exc.orig.sqlstate == "23P01"

            assert (
                exc.orig.diag.constraint_name
                == "ex_bookings_no_court_overlap"
            )

            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(
                attempt_booking,
                data["player_ids"][0],
                True,
            ),
            executor.submit(
                attempt_booking,
                data["player_ids"][1],
                False,
            ),
        ]

        results = [
            future.result(timeout=20)
            for future in futures
        ]

    assert sorted(results) == [
        "committed",
        "conflict",
    ]

    with Session(test_engine) as session:
        count = session.scalar(
            select(func.count())
            .select_from(CommunityBooking)
            .where(
                CommunityBooking.court_unit_id
                == data["unit_id"],
                CommunityBooking.status == "confirmed",
            )
        )

        assert count == 1