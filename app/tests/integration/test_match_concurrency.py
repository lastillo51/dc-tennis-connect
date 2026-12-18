"""Cross-service PostgreSQL concurrency verification."""

import os
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session
from app.api.schemas.match import MatchRequestCreate

from app.api.services.match_service import (
    MatchConflict,
    accept_match,
    associate_booking,
    create_match,
)
from app.api.services.scheduling_service import (
    SchedulingConflict,
    cancel_booking,
    create_booking,
)
from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    MatchRequest,
    Player,
    PlayerProfile,
)
from app.tests.fixtures.scheduling import (
    build_scheduling_data,
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)


@pytest.fixture
def committed_match_data(test_engine):
    """Create isolated committed records for concurrent tests."""

    assert test_engine.url.database == "dc_tennis_test"

    with test_engine.connect() as connection:
        assert connection.execute(
            text("SELECT current_database()")
        ).scalar_one() == "dc_tennis_test"

    with Session(test_engine) as db:
        with db.begin():
            data = build_scheduling_data(db)

            for player_id in (
                data["player_one_id"],
                data["player_two_id"],
            ):
                db.add(
                    PlayerProfile(
                        player_id=player_id,
                        skill_level="intermediate",
                        playing_preference="singles",
                        discoverable=True,
                    )
                )

    player_ids = [
        data["player_one_id"],
        data["player_two_id"],
    ]

    unit_ids = [
        data["unit_one_id"],
        data["unit_two_id"],
    ]

    try:
        yield data

    finally:
        with Session(test_engine) as db:
            with db.begin():
                db.execute(
                    delete(MatchRequest).where(
                        MatchRequest.sender_id.in_(player_ids),
                        MatchRequest.recipient_id.in_(player_ids),
                    )
                )

                db.execute(
                    delete(CommunityBooking).where(
                        CommunityBooking.court_unit_id.in_(unit_ids)
                    )
                )

                db.execute(
                    delete(CourtUnit).where(
                        CourtUnit.id.in_(unit_ids)
                    )
                )

                db.execute(
                    delete(Player).where(
                        Player.id.in_(player_ids)
                    )
                )

                db.execute(
                    delete(Court).where(
                        Court.id == data["court_id"]
                    )
                )


def run_concurrently(engine, first, second):
    """Execute operations in independent transactions."""

    barrier = Barrier(2, timeout=10)

    def attempt(operation):
        try:
            with Session(engine) as db:
                with db.begin():
                    db.execute(
                        text("SET LOCAL lock_timeout = '5s'")
                    )

                    db.execute(
                        text("SET LOCAL statement_timeout = '10s'")
                    )

                    isolation = db.execute(
                        text("SHOW transaction_isolation")
                    ).scalar_one()

                    assert isolation == "read committed"

                    barrier.wait()

                    operation(db)

            return "committed", None

        except (MatchConflict, SchedulingConflict) as exc:
            return "conflict", str(exc)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(attempt, operation)
            for operation in (first, second)
        ]

        return [
            future.result(timeout=30)
            for future in futures
        ]


def prepare_invitation(engine, data):
    """Create a committed booking and pending invitation."""

    with Session(engine) as db:
        with db.begin():
            booking = create_booking(
                db,
                player_id=data["player_one_id"],
                court_unit_id=data["unit_one_id"],
                starts_at=data["starts_at"],
                now=data["now"],
            )

            match = create_match(
                db,
                player_id=data["player_one_id"],
                data=MatchRequestCreate(
                    recipient_id=data["player_two_id"],
                    playing_preference="singles",
                    booking_id=booking.id,
                ),
                now=data["now"],
            )

            return booking.id, match.id


def test_concurrent_acceptance_and_booking_creation(
    test_engine,
    committed_match_data,
):
    data = committed_match_data

    _, match_id = prepare_invitation(
        test_engine,
        data,
    )

    def accept_operation(db):
        accept_match(
            db,
            player_id=data["player_two_id"],
            match_id=match_id,
            now=data["now"],
        )

    def booking_operation(db):
        create_booking(
            db,
            player_id=data["player_two_id"],
            court_unit_id=data["unit_two_id"],
            starts_at=data["starts_at"],
            now=data["now"],
        )

    results = run_concurrently(
        test_engine,
        accept_operation,
        booking_operation,
    )

    assert sorted(
        result[0] for result in results
    ) == ["committed", "conflict"]

    conflicts = [
        message
        for status, message in results
        if status == "conflict"
    ]

    assert "overlapping" in conflicts[0]

    with Session(test_engine) as db:
        match = db.get(MatchRequest, match_id)

        bookings = db.scalar(
            select(func.count())
            .select_from(CommunityBooking)
            .where(
                CommunityBooking.player_id
                == data["player_two_id"],
                CommunityBooking.status == "confirmed",
            )
        )

        accepted = int(match.status == "accepted")

        assert accepted + bookings == 1


def test_concurrent_reverse_invitations(
    test_engine,
    committed_match_data,
):
    data = committed_match_data

    def first(db):
        create_match(
            db,
            player_id=data["player_one_id"],
            data=MatchRequestCreate(
                recipient_id=data["player_two_id"],
                playing_preference="singles",
            ),
            now=data["now"],
        )

    def second(db):
        create_match(
            db,
            player_id=data["player_two_id"],
            data=MatchRequestCreate(
                recipient_id=data["player_one_id"],
                playing_preference="singles",
            ),
            now=data["now"],
        )

    results = run_concurrently(
        test_engine,
        first,
        second,
    )

    assert sorted(
        result[0] for result in results
    ) == ["committed", "conflict"]

    with Session(test_engine) as db:
        count = db.scalar(
            select(func.count())
            .select_from(MatchRequest)
            .where(
                MatchRequest.sender_id.in_([
                    data["player_one_id"],
                    data["player_two_id"],
                ]),
                MatchRequest.recipient_id.in_([
                    data["player_one_id"],
                    data["player_two_id"],
                ]),
                MatchRequest.status == "pending",
            )
        )

        assert count == 1


def test_concurrent_double_acceptance(
    test_engine,
    committed_match_data,
):
    data = committed_match_data

    _, match_id = prepare_invitation(
        test_engine,
        data,
    )

    def operation(db):
        accept_match(
            db,
            player_id=data["player_two_id"],
            match_id=match_id,
            now=data["now"],
        )

    results = run_concurrently(
        test_engine,
        operation,
        operation,
    )

    assert sorted(
        result[0] for result in results
    ) == ["committed", "conflict"]

    with Session(test_engine) as db:
        match = db.get(MatchRequest, match_id)

        assert match.status == "accepted"


def test_concurrent_acceptance_and_booking_cancellation(
    test_engine,
    committed_match_data,
):
    data = committed_match_data

    booking_id, match_id = prepare_invitation(
        test_engine,
        data,
    )

    def accept_operation(db):
        accept_match(
            db,
            player_id=data["player_two_id"],
            match_id=match_id,
            now=data["now"],
        )

    def cancel_operation(db):
        cancel_booking(
            db,
            player_id=data["player_one_id"],
            booking_id=booking_id,
            now=data["now"],
        )

    results = run_concurrently(
        test_engine,
        accept_operation,
        cancel_operation,
    )

    # Cancellation must always succeed.
    assert results[1][0] == "committed"

    # Acceptance may succeed first, or be rejected
    # after cancellation has committed.
    assert results[0][0] in (
        "committed",
        "conflict",
    )

    with Session(test_engine) as db:
        booking = db.get(
            CommunityBooking,
            booking_id,
        )

        match = db.get(
            MatchRequest,
            match_id,
        )

        assert booking.status == "cancelled"
        assert match.status == "cancelled"
        assert match.cancelled_at is not None


@pytest.fixture
def third_match_player(
    test_engine,
    committed_match_data,
):
    """Create an additional committed fictional player."""

    assert test_engine.url.database == "dc_tennis_test"

    with Session(test_engine) as db:
        with db.begin():
            player = Player(
                email=(
                    f"match-concurrency-{uuid4().hex}"
                    "@example.test"
                ),
                password_hash="fictional-test-hash",
                display_name="Third Concurrent Player",
                is_active=True,
            )

            db.add(player)
            db.flush()

            player_id = player.id

            db.add(
                PlayerProfile(
                    player_id=player_id,
                    skill_level="intermediate",
                    playing_preference="singles",
                    discoverable=True,
                )
            )

    try:
        yield player_id

    finally:
        with Session(test_engine) as db:
            with db.begin():
                db.execute(
                    delete(MatchRequest).where(
                        MatchRequest.sender_id == player_id
                    )
                )

                db.execute(
                    delete(MatchRequest).where(
                        MatchRequest.recipient_id == player_id
                    )
                )

                db.execute(
                    delete(CommunityBooking).where(
                        CommunityBooking.player_id == player_id
                    )
                )

                db.execute(
                    delete(Player).where(
                        Player.id == player_id
                    )
                )


def test_concurrent_overlapping_match_acceptance(
    test_engine,
    committed_match_data,
    third_match_player,
):
    data = committed_match_data

    _, first_match_id = prepare_invitation(
        test_engine,
        data,
    )

    with Session(test_engine) as db:
        with db.begin():
            booking = create_booking(
                db,
                player_id=third_match_player,
                court_unit_id=data["unit_two_id"],
                starts_at=data["starts_at"],
                now=data["now"],
            )

            match = create_match(
                db,
                player_id=third_match_player,
                data=MatchRequestCreate(
                    recipient_id=data["player_two_id"],
                    playing_preference="singles",
                    booking_id=booking.id,
                ),
                now=data["now"],
            )

            second_match_id = match.id

    def first_operation(db):
        accept_match(
            db,
            player_id=data["player_two_id"],
            match_id=first_match_id,
            now=data["now"],
        )

    def second_operation(db):
        accept_match(
            db,
            player_id=data["player_two_id"],
            match_id=second_match_id,
            now=data["now"],
        )

    results = run_concurrently(
        test_engine,
        first_operation,
        second_operation,
    )

    assert sorted(
        status for status, _ in results
    ) == ["committed", "conflict"]

    conflicts = [
        message
        for status, message in results
        if status == "conflict"
    ]

    assert "overlapping accepted match" in conflicts[0]

    with Session(test_engine) as db:
        first = db.get(
            MatchRequest,
            first_match_id,
        )

        second = db.get(
            MatchRequest,
            second_match_id,
        )

        assert sorted([
            first.status,
            second.status,
        ]) == ["accepted", "pending"]


def test_concurrent_association_and_booking_creation(
    test_engine,
    committed_match_data,
):
    data = committed_match_data

    with Session(test_engine) as db:
        with db.begin():
            booking = create_booking(
                db,
                player_id=data["player_one_id"],
                court_unit_id=data["unit_one_id"],
                starts_at=data["starts_at"],
                now=data["now"],
            )

            match = create_match(
                db,
                player_id=data["player_one_id"],
                data=MatchRequestCreate(
                    recipient_id=data["player_two_id"],
                    playing_preference="singles",
                ),
                now=data["now"],
            )

            accept_match(
                db,
                player_id=data["player_two_id"],
                match_id=match.id,
                now=data["now"],
            )

            booking_id = booking.id
            match_id = match.id

    def association_operation(db):
        associate_booking(
            db,
            player_id=data["player_one_id"],
            match_id=match_id,
            booking_id=booking_id,
            now=data["now"],
        )

    def booking_operation(db):
        create_booking(
            db,
            player_id=data["player_two_id"],
            court_unit_id=data["unit_two_id"],
            starts_at=data["starts_at"],
            now=data["now"],
        )

    results = run_concurrently(
        test_engine,
        association_operation,
        booking_operation,
    )

    assert sorted(
        status for status, _ in results
    ) == ["committed", "conflict"]

    conflicts = [
        message
        for status, message in results
        if status == "conflict"
    ]

    assert "overlapping" in conflicts[0]

    with Session(test_engine) as db:
        match = db.get(MatchRequest, match_id)

        personal_bookings = db.scalar(
            select(func.count())
            .select_from(CommunityBooking)
            .where(
                CommunityBooking.player_id
                == data["player_two_id"],
                CommunityBooking.status == "confirmed",
            )
        )

        assert match.status == "accepted"

        associated = int(
            match.booking_id == booking_id
        )

        assert associated + personal_bookings == 1