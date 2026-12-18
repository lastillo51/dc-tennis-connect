"""Concurrent scheduling service integration tests."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.api.services.scheduling_service import (
    SchedulingConflict,
    create_booking,
)
from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    Player,
)
from app.tests.fixtures.scheduling import (
    build_scheduling_data,
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)


@pytest.fixture
def committed_scheduling_data(test_engine):
    """Create committed fixtures for independent sessions."""

    if test_engine.url.database != "dc_tennis_test":
        raise RuntimeError(
            "Concurrency tests require dc_tennis_test"
        )

    with test_engine.connect() as connection:
        database = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        if database != "dc_tennis_test":
            raise RuntimeError(
                "Connected database identity mismatch"
            )

    with Session(test_engine) as session:
        with session.begin():
            data = build_scheduling_data(session)

    unit_ids = [
        data["unit_one_id"],
        data["unit_two_id"],
    ]

    player_ids = [
        data["player_one_id"],
        data["player_two_id"],
    ]

    try:
        yield data

    finally:
        # Remove only records created by this fixture.
        with Session(test_engine) as session:
            with session.begin():
                session.execute(
                    delete(CommunityBooking).where(
                        CommunityBooking.court_unit_id.in_(
                            unit_ids
                        )
                    )
                )

                session.execute(
                    delete(CourtUnit).where(
                        CourtUnit.id.in_(unit_ids)
                    )
                )

                session.execute(
                    delete(Player).where(
                        Player.id.in_(player_ids)
                    )
                )

                session.execute(
                    delete(Court).where(
                        Court.id == data["court_id"]
                    )
                )


def run_concurrent_attempts(
    engine,
    data,
    requests,
):
    """Run two booking attempts in independent transactions."""

    barrier = Barrier(2, timeout=10)

    def attempt(request):
        try:
            with Session(engine) as session:
                with session.begin():
                    session.execute(
                        text(
                            "SET LOCAL lock_timeout = '5s'"
                        )
                    )

                    session.execute(
                        text(
                            "SET LOCAL statement_timeout = '10s'"
                        )
                    )

                    isolation = session.execute(
                        text("SHOW transaction_isolation")
                    ).scalar_one()

                    assert isolation == "read committed"

                    barrier.wait()

                    create_booking(
                        session,
                        player_id=request["player_id"],
                        court_unit_id=request["court_unit_id"],
                        starts_at=request["starts_at"],
                        now=data["now"],
                    )

            return ("committed", None)

        except SchedulingConflict as exc:
            return ("conflict", str(exc))

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(attempt, request)
            for request in requests
        ]

        results = [
            future.result(timeout=30)
            for future in futures
        ]

    return results


def assert_one_success_one_conflict(
    results,
    expected_message,
):
    """Require exactly one success and one expected conflict."""

    statuses = sorted(
        status for status, _ in results
    )

    assert statuses == [
        "committed",
        "conflict",
    ]

    conflicts = [
        message
        for status, message in results
        if status == "conflict"
    ]

    assert len(conflicts) == 1
    assert expected_message in conflicts[0]


def test_concurrent_player_booking_limit(
    test_engine,
    committed_scheduling_data,
):
    """Concurrent requests cannot exceed three future bookings."""

    data = committed_scheduling_data

    # Give the player two existing future bookings.
    with Session(test_engine) as session:
        with session.begin():
            for offset in (0, 1):
                create_booking(
                    session,
                    player_id=data["player_one_id"],
                    court_unit_id=data["unit_one_id"],
                    starts_at=(
                        data["starts_at"]
                        + timedelta(hours=offset)
                    ),
                    now=data["now"],
                )

    requests = [
        {
            "player_id": data["player_one_id"],
            "court_unit_id": data["unit_one_id"],
            "starts_at": (
                data["starts_at"]
                + timedelta(hours=2)
            ),
        },
        {
            "player_id": data["player_one_id"],
            "court_unit_id": data["unit_two_id"],
            "starts_at": (
                data["starts_at"]
                + timedelta(hours=3)
            ),
        },
    ]

    results = run_concurrent_attempts(
        test_engine,
        data,
        requests,
    )

    assert_one_success_one_conflict(
        results,
        "Maximum future booking limit",
    )

    with Session(test_engine) as session:
        count = session.scalar(
            select(func.count())
            .select_from(CommunityBooking)
            .where(
                CommunityBooking.player_id
                == data["player_one_id"],
                CommunityBooking.status == "confirmed",
                CommunityBooking.starts_at > data["now"],
            )
        )

        assert count == 3


def test_concurrent_personal_overlap(
    test_engine,
    committed_scheduling_data,
):
    """One player cannot book two courts simultaneously."""

    data = committed_scheduling_data

    requests = [
        {
            "player_id": data["player_one_id"],
            "court_unit_id": unit_id,
            "starts_at": data["starts_at"],
        }
        for unit_id in (
            data["unit_one_id"],
            data["unit_two_id"],
        )
    ]

    results = run_concurrent_attempts(
        test_engine,
        data,
        requests,
    )

    assert_one_success_one_conflict(
        results,
        "Player already has an overlapping booking",
    )

    with Session(test_engine) as session:
        count = session.scalar(
            select(func.count())
            .select_from(CommunityBooking)
            .where(
                CommunityBooking.player_id
                == data["player_one_id"],
                CommunityBooking.status == "confirmed",
            )
        )

        assert count == 1


def test_concurrent_court_overlap(
    test_engine,
    committed_scheduling_data,
):
    """Two players cannot book the same court simultaneously."""

    data = committed_scheduling_data

    requests = [
        {
            "player_id": player_id,
            "court_unit_id": data["unit_one_id"],
            "starts_at": data["starts_at"],
        }
        for player_id in (
            data["player_one_id"],
            data["player_two_id"],
        )
    ]

    results = run_concurrent_attempts(
        test_engine,
        data,
        requests,
    )

    assert_one_success_one_conflict(
        results,
        "Court unit already has an overlapping booking",
    )

    with Session(test_engine) as session:
        count = session.scalar(
            select(func.count())
            .select_from(CommunityBooking)
            .where(
                CommunityBooking.court_unit_id
                == data["unit_one_id"],
                CommunityBooking.status == "confirmed",
            )
        )

        assert count == 1