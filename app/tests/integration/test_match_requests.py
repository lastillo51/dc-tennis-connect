"""PostgreSQL integration tests for match requests."""

import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    MatchRequest,
    Player,
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)


@pytest.fixture
def players(db_session):
    """Create three independent fictional players."""

    records = []

    for name in ("Sender", "Recipient", "Third Player"):
        player = Player(
            email=f"match-{uuid4().hex}@example.test",
            password_hash="fictional-test-hash",
            display_name=name,
            is_active=True,
        )

        db_session.add(player)
        records.append(player)

    db_session.flush()

    return tuple(records)


@pytest.fixture
def booking(db_session, players):
    """Create a fictional court and confirmed booking."""

    sender, _, _ = players

    court = Court(
        name=f"Match Test Court {uuid4().hex[:8]}",
        address="Fictional Address, Washington, DC",
        number_of_courts=1,
        public_access=True,
        availability_status="unknown",
        reservation_required=None,
    )

    db_session.add(court)
    db_session.flush()

    unit = CourtUnit(
        court_id=court.id,
        unit_number=1,
        enabled=True,
    )

    db_session.add(unit)
    db_session.flush()

    start = (
        datetime.now(timezone.utc)
        + timedelta(days=1)
    ).replace(
        hour=15,
        minute=0,
        second=0,
        microsecond=0,
    )

    record = CommunityBooking(
        court_unit_id=unit.id,
        player_id=sender.id,
        starts_at=start,
        ends_at=start + timedelta(hours=1),
        status="confirmed",
    )

    db_session.add(record)
    db_session.flush()

    return record


def make_match(players, **overrides):
    """Construct a valid pending invitation."""

    sender, recipient, _ = players

    values = {
        "sender_id": sender.id,
        "recipient_id": recipient.id,
        "playing_preference": "singles",
    }

    values.update(overrides)

    return MatchRequest(**values)


def persist(db_session, record):
    db_session.add(record)
    db_session.flush()
    db_session.refresh(record)

    return record


def assert_integrity_error(
    db_session,
    record,
    sqlstate,
    constraint_names=None,
):
    """Verify an expected PostgreSQL integrity violation."""

    with pytest.raises(IntegrityError) as captured:
        with db_session.begin_nested():
            db_session.add(record)
            db_session.flush()

    original = captured.value.orig

    assert original.sqlstate == sqlstate

    if constraint_names is not None:
        assert (
            original.diag.constraint_name
            in constraint_names
        )


def test_valid_match_request_persists(
    db_session,
    players,
):
    sender, recipient, _ = players

    record = persist(
        db_session,
        make_match(
            players,
            message="Would you like to play tennis?",
        ),
    )

    match_id = record.id

    db_session.expire_all()

    stored = db_session.get(
        MatchRequest,
        match_id,
    )

    assert stored is not None
    assert stored.sender_id == sender.id
    assert stored.recipient_id == recipient.id
    assert stored.playing_preference == "singles"

    assert stored.message == (
        "Would you like to play tennis?"
    )


def test_match_defaults_to_pending(
    db_session,
    players,
):
    record = persist(
        db_session,
        make_match(players),
    )

    assert record.status == "pending"
    assert record.responded_at is None
    assert record.cancelled_at is None


def test_database_match_status_default(
    db_session,
    players,
):
    """Verify the database default independently of the ORM."""

    sender, recipient, _ = players

    status = db_session.execute(
        text("""
            INSERT INTO match_requests (
                sender_id,
                recipient_id,
                playing_preference
            )
            VALUES (
                :sender_id,
                :recipient_id,
                'singles'
            )
            RETURNING status
        """),
        {
            "sender_id": sender.id,
            "recipient_id": recipient.id,
        },
    ).scalar_one()

    assert status == "pending"


def test_invitation_without_booking(
    db_session,
    players,
):
    record = persist(
        db_session,
        make_match(players),
    )

    assert record.booking_id is None


def test_invitation_with_booking(
    db_session,
    players,
    booking,
):
    record = persist(
        db_session,
        make_match(
            players,
            booking_id=booking.id,
        ),
    )

    assert record.booking_id == booking.id


def test_self_invitation_rejected(
    db_session,
    players,
):
    sender, _, _ = players

    record = make_match(
        players,
        recipient_id=sender.id,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_distinct_players"},
    )


@pytest.mark.parametrize(
    "status",
    ["invalid", "completed", ""],
)
def test_invalid_match_status_rejected(
    db_session,
    players,
    status,
):
    record = make_match(
        players,
        status=status,
    )

    # An unsupported status violates both the valid-status
    # constraint and the lifecycle-state constraint.
    assert_integrity_error(
        db_session,
        record,
        "23514",
        {
            "ck_match_requests_status",
            "ck_match_requests_state_timestamps",
        },
    )


@pytest.mark.parametrize(
    "preference",
    ["invalid", "basketball", ""],
)
def test_invalid_match_preference_rejected(
    db_session,
    players,
    preference,
):
    record = make_match(
        players,
        playing_preference=preference,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_preference"},
    )


@pytest.mark.parametrize(
    "field,model",
    [
        ("sender_id", Player),
        ("recipient_id", Player),
        ("booking_id", CommunityBooking),
    ],
)
def test_unknown_foreign_key_rejected(
    db_session,
    players,
    field,
    model,
):
    missing_id = -1

    assert db_session.get(
        model,
        missing_id,
    ) is None

    record = make_match(
        players,
        **{field: missing_id},
    )

    assert_integrity_error(
        db_session,
        record,
        "23503",
    )


def test_duplicate_pending_invitation_rejected(
    db_session,
    players,
):
    persist(
        db_session,
        make_match(players),
    )

    duplicate = make_match(players)

    assert_integrity_error(
        db_session,
        duplicate,
        "23505",
        {"uq_match_requests_active_pair"},
    )


def test_reverse_direction_duplicate_rejected(
    db_session,
    players,
):
    sender, recipient, _ = players

    persist(
        db_session,
        make_match(players),
    )

    reverse = make_match(
        players,
        sender_id=recipient.id,
        recipient_id=sender.id,
    )

    assert_integrity_error(
        db_session,
        reverse,
        "23505",
        {"uq_match_requests_active_pair"},
    )


def test_accepted_match_blocks_duplicate(
    db_session,
    players,
):
    record = persist(
        db_session,
        make_match(players),
    )

    record.status = "accepted"
    record.responded_at = record.created_at

    db_session.flush()

    duplicate = make_match(players)

    assert_integrity_error(
        db_session,
        duplicate,
        "23505",
        {"uq_match_requests_active_pair"},
    )


def test_multiple_active_invitations_for_booking_rejected(
    db_session,
    players,
    booking,
):
    _, _, third = players

    persist(
        db_session,
        make_match(
            players,
            booking_id=booking.id,
        ),
    )

    # Use a different recipient to isolate the booking
    # uniqueness index from the player-pair index.
    duplicate = make_match(
        players,
        recipient_id=third.id,
        booking_id=booking.id,
    )

    assert_integrity_error(
        db_session,
        duplicate,
        "23505",
        {"uq_match_requests_active_booking"},
    )


def test_different_player_pairs_allowed(
    db_session,
    players,
):
    _, _, third = players

    first = persist(
        db_session,
        make_match(players),
    )

    second = persist(
        db_session,
        make_match(
            players,
            recipient_id=third.id,
        ),
    )

    assert first.id != second.id


def test_declined_invitation_releases_pair(
    db_session,
    players,
):
    original = persist(
        db_session,
        make_match(players),
    )

    original.status = "declined"
    original.responded_at = original.created_at

    db_session.flush()

    replacement = persist(
        db_session,
        make_match(players),
    )

    assert replacement.id != original.id
    assert replacement.status == "pending"


def test_cancelled_invitation_releases_pair(
    db_session,
    players,
):
    original = persist(
        db_session,
        make_match(players),
    )

    original.status = "cancelled"
    original.cancelled_at = original.created_at

    db_session.flush()

    replacement = persist(
        db_session,
        make_match(players),
    )

    assert replacement.id != original.id


def test_cancelled_invitation_releases_booking(
    db_session,
    players,
    booking,
):
    _, _, third = players

    original = persist(
        db_session,
        make_match(
            players,
            booking_id=booking.id,
        ),
    )

    original.status = "cancelled"
    original.cancelled_at = original.created_at

    db_session.flush()

    replacement = persist(
        db_session,
        make_match(
            players,
            recipient_id=third.id,
            booking_id=booking.id,
        ),
    )

    assert replacement.id != original.id
    assert replacement.booking_id == booking.id


def test_declined_invitation_releases_booking(
    db_session,
    players,
    booking,
):
    _, _, third = players

    original = persist(
        db_session,
        make_match(
            players,
            booking_id=booking.id,
        ),
    )

    original.status = "declined"
    original.responded_at = original.created_at

    db_session.flush()

    replacement = persist(
        db_session,
        make_match(
            players,
            recipient_id=third.id,
            booking_id=booking.id,
        ),
    )

    assert replacement.booking_id == booking.id


@pytest.mark.parametrize(
    "status",
    ["invalid", "finished", ""],
)
def test_response_status_requires_timestamp(
    db_session,
    players,
    status,
):
    record = make_match(
        players,
        status=status,
        responded_at=None,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_state_timestamps"},
    )


def test_pending_cannot_have_response_timestamp(
    db_session,
    players,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        created_at=now,
        responded_at=now,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_state_timestamps"},
    )


def test_pending_cannot_have_cancellation_timestamp(
    db_session,
    players,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        created_at=now,
        cancelled_at=now,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_state_timestamps"},
    )


def test_cancelled_status_requires_timestamp(
    db_session,
    players,
):
    record = make_match(
        players,
        status="cancelled",
        cancelled_at=None,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_state_timestamps"},
    )


def test_accepted_cannot_have_cancellation_timestamp(
    db_session,
    players,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        status="accepted",
        created_at=now,
        responded_at=now,
        cancelled_at=now,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_state_timestamps"},
    )


def test_response_cannot_predate_creation(
    db_session,
    players,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        status="accepted",
        created_at=now,
        responded_at=now - timedelta(minutes=1),
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_response_time"},
    )


def test_cancellation_cannot_predate_creation(
    db_session,
    players,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        status="cancelled",
        created_at=now,
        cancelled_at=now - timedelta(minutes=1),
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_cancel_time"},
    )


def test_cancellation_cannot_predate_response(
    db_session,
    players,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        status="cancelled",
        created_at=now,
        responded_at=now + timedelta(minutes=2),
        cancelled_at=now + timedelta(minutes=1),
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_event_order"},
    )


def test_valid_accepted_match(
    db_session,
    players,
):
    record = persist(
        db_session,
        make_match(players),
    )

    record.status = "accepted"
    record.responded_at = record.created_at

    db_session.flush()
    db_session.refresh(record)

    assert record.status == "accepted"
    assert record.responded_at is not None
    assert record.cancelled_at is None


def test_accepted_match_can_be_cancelled(
    db_session,
    players,
):
    record = persist(
        db_session,
        make_match(players),
    )

    record.status = "accepted"
    record.responded_at = record.created_at

    db_session.flush()

    record.status = "cancelled"
    record.cancelled_at = record.responded_at

    db_session.flush()
    db_session.refresh(record)

    assert record.status == "cancelled"
    assert record.responded_at is not None
    assert record.cancelled_at is not None


def test_match_timestamps_are_timezone_aware(
    db_session,
    players,
):
    record = persist(
        db_session,
        make_match(players),
    )

    assert record.created_at.utcoffset() is not None
    assert record.updated_at.utcoffset() is not None


def test_failed_match_insert_preserves_transaction(
    db_session,
    players,
):
    sender, recipient, _ = players

    invalid = make_match(
        players,
        recipient_id=sender.id,
    )

    assert_integrity_error(
        db_session,
        invalid,
        "23514",
        {"ck_match_requests_distinct_players"},
    )

    valid = persist(
        db_session,
        make_match(players),
    )

    stored = db_session.scalar(
        select(MatchRequest.id).where(
            MatchRequest.sender_id == sender.id,
            MatchRequest.recipient_id == recipient.id,
        )
    )

    assert stored == valid.id


def test_completed_match_releases_active_pair(
    db_session,
    players,
    booking,
):
    original = persist(
        db_session,
        make_match(
            players,
            booking_id=booking.id,
        ),
    )

    original.status = "completed"
    original.responded_at = original.created_at
    original.completed_at = original.created_at

    db_session.flush()

    replacement = persist(
        db_session,
        make_match(players),
    )

    assert replacement.id != original.id
    assert original.status == "completed"


def test_expired_match_releases_active_pair(
    db_session,
    players,
):
    original = persist(
        db_session,
        make_match(players),
    )

    original.status = "expired"
    original.expired_at = original.created_at

    db_session.flush()

    replacement = persist(
        db_session,
        make_match(players),
    )

    assert replacement.id != original.id
    assert original.status == "expired"


def test_completed_match_requires_booking(
    db_session,
    players,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        status="completed",
        created_at=now,
        responded_at=now,
        completed_at=now,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_state_timestamps"},
    )


def test_completed_match_requires_timestamp(
    db_session,
    players,
    booking,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        booking_id=booking.id,
        status="completed",
        created_at=now,
        responded_at=now,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_state_timestamps"},
    )


def test_expired_match_requires_timestamp(
    db_session,
    players,
):
    record = make_match(
        players,
        status="expired",
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_state_timestamps"},
    )


def test_completion_cannot_predate_response(
    db_session,
    players,
    booking,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        booking_id=booking.id,
        status="completed",
        created_at=now,
        responded_at=now + timedelta(minutes=2),
        completed_at=now + timedelta(minutes=1),
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_completion_order"},
    )


def test_expiration_cannot_predate_response(
    db_session,
    players,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        status="expired",
        created_at=now,
        responded_at=now + timedelta(minutes=2),
        expired_at=now + timedelta(minutes=1),
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_expiration_order"},
    )


def test_pending_match_cannot_have_completion_timestamp(
    db_session,
    players,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        created_at=now,
        completed_at=now,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_state_timestamps"},
    )


def test_pending_match_cannot_have_expiration_timestamp(
    db_session,
    players,
):
    now = datetime.now(timezone.utc)

    record = make_match(
        players,
        created_at=now,
        expired_at=now,
    )

    assert_integrity_error(
        db_session,
        record,
        "23514",
        {"ck_match_requests_state_timestamps"},
    )


@pytest.mark.parametrize(
    "status,timestamp_field",
    [
        ("completed", "completed_at"),
        ("expired", "expired_at"),
    ],
)
def test_terminal_match_releases_booking_index(
    db_session,
    players,
    booking,
    status,
    timestamp_field,
):
    _, _, third = players

    original = persist(
        db_session,
        make_match(
            players,
            booking_id=booking.id,
        ),
    )

    original.status = status

    if status == "completed":
        original.responded_at = original.created_at

    setattr(
        original,
        timestamp_field,
        original.created_at,
    )

    db_session.flush()

    replacement = persist(
        db_session,
        make_match(
            players,
            recipient_id=third.id,
            booking_id=booking.id,
        ),
    )

    assert replacement.id != original.id
    assert replacement.booking_id == booking.id