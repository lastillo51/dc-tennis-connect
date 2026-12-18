"""Unit tests for match lifecycle rules."""

from datetime import datetime, timedelta, timezone

import pytest

from app.api.services.match_lifecycle import (
    MatchStatus,
    apply_lifecycle_transition,
    determine_lifecycle_status,
)
from app.db.models import CommunityBooking, MatchRequest


NOW = datetime(
    2026, 12, 9, 15, 0,
    tzinfo=timezone.utc,
)


def make_match(**overrides):
    values = {
        "id": 1,
        "sender_id": 10,
        "recipient_id": 20,
        "playing_preference": "singles",
        "status": "pending",
        "created_at": NOW - timedelta(days=1),
        "updated_at": NOW - timedelta(days=1),
    }

    values.update(overrides)

    return MatchRequest(**values)


def make_booking(**overrides):
    values = {
        "id": 100,
        "court_unit_id": 1,
        "player_id": 10,
        "starts_at": NOW + timedelta(hours=1),
        "ends_at": NOW + timedelta(hours=2),
        "status": "confirmed",
    }

    values.update(overrides)

    return CommunityBooking(**values)


def test_recent_pending_invitation_remains_pending():
    match = make_match()

    assert determine_lifecycle_status(
        match,
        None,
        now=NOW,
    ) == MatchStatus.PENDING


def test_pending_invitation_expires_after_seven_days():
    match = make_match(
        created_at=NOW - timedelta(days=7),
    )

    assert determine_lifecycle_status(
        match,
        None,
        now=NOW,
    ) == MatchStatus.EXPIRED


def test_pending_invitation_expires_when_booking_starts():
    match = make_match(booking_id=100)

    booking = make_booking(
        starts_at=NOW,
        ends_at=NOW + timedelta(hours=1),
    )

    assert determine_lifecycle_status(
        match,
        booking,
        now=NOW,
    ) == MatchStatus.EXPIRED


def test_accepted_future_match_remains_accepted():
    match = make_match(
        status="accepted",
        booking_id=100,
        responded_at=NOW - timedelta(hours=1),
    )

    assert determine_lifecycle_status(
        match,
        make_booking(),
        now=NOW,
    ) == MatchStatus.ACCEPTED


def test_accepted_in_progress_match_remains_accepted():
    match = make_match(
        status="accepted",
        booking_id=100,
        responded_at=NOW - timedelta(hours=1),
    )

    booking = make_booking(
        starts_at=NOW - timedelta(minutes=30),
        ends_at=NOW + timedelta(minutes=30),
    )

    assert determine_lifecycle_status(
        match,
        booking,
        now=NOW,
    ) == MatchStatus.ACCEPTED


def test_accepted_match_completes_when_booking_ends():
    match = make_match(
        status="accepted",
        booking_id=100,
        responded_at=NOW - timedelta(hours=2),
    )

    booking = make_booking(
        starts_at=NOW - timedelta(hours=1),
        ends_at=NOW,
    )

    assert determine_lifecycle_status(
        match,
        booking,
        now=NOW,
    ) == MatchStatus.COMPLETED


def test_unscheduled_accepted_match_expires():
    match = make_match(
        status="accepted",
        created_at=NOW - timedelta(days=8),
        responded_at=NOW - timedelta(days=7),
    )

    assert determine_lifecycle_status(
        match,
        None,
        now=NOW,
    ) == MatchStatus.EXPIRED


@pytest.mark.parametrize(
    "status",
    ["pending", "accepted"],
)
def test_cancelled_booking_cancels_active_match(status):
    match = make_match(
        status=status,
        booking_id=100,
        responded_at=(
            NOW - timedelta(hours=1)
            if status == "accepted"
            else None
        ),
    )

    booking = make_booking(
        status="cancelled",
    )

    assert determine_lifecycle_status(
        match,
        booking,
        now=NOW,
    ) == MatchStatus.CANCELLED


@pytest.mark.parametrize(
    "status",
    ["declined", "cancelled", "completed", "expired"],
)
def test_terminal_match_status_remains_unchanged(status):
    match = make_match(status=status)

    assert determine_lifecycle_status(
        match,
        None,
        now=NOW,
    ).value == status


def test_lifecycle_transition_sets_expiration_timestamp():
    match = make_match(
        created_at=NOW - timedelta(days=7),
    )

    changed = apply_lifecycle_transition(
        match,
        None,
        now=NOW,
    )

    assert changed is True
    assert match.status == "expired"
    assert match.expired_at == NOW
    assert match.updated_at == NOW


def test_lifecycle_transition_sets_completion_timestamp():
    match = make_match(
        status="accepted",
        booking_id=100,
        responded_at=NOW - timedelta(hours=2),
    )

    booking = make_booking(
        starts_at=NOW - timedelta(hours=1),
        ends_at=NOW,
    )

    changed = apply_lifecycle_transition(
        match,
        booking,
        now=NOW,
    )

    assert changed is True
    assert match.status == "completed"
    assert match.completed_at == NOW


def test_lifecycle_transition_sets_cancellation_timestamp():
    match = make_match(
        booking_id=100,
    )

    booking = make_booking(
        status="cancelled",
    )

    changed = apply_lifecycle_transition(
        match,
        booking,
        now=NOW,
    )

    assert changed is True
    assert match.status == "cancelled"
    assert match.cancelled_at == NOW


def test_unchanged_match_is_not_modified():
    match = make_match()

    original_updated_at = match.updated_at

    changed = apply_lifecycle_transition(
        match,
        None,
        now=NOW,
    )

    assert changed is False
    assert match.status == "pending"
    assert match.updated_at == original_updated_at


def test_lifecycle_rejects_naive_datetime():
    match = make_match()

    with pytest.raises(
        ValueError,
        match="Timezone-aware",
    ):
        determine_lifecycle_status(
            match,
            None,
            now=NOW.replace(tzinfo=None),
        )


def test_missing_associated_booking_rejected():
    match = make_match(
        booking_id=100,
    )

    with pytest.raises(
        ValueError,
        match="Associated booking",
    ):
        determine_lifecycle_status(
            match,
            None,
            now=NOW,
        )


def test_incorrect_associated_booking_rejected():
    match = make_match(
        booking_id=100,
    )

    with pytest.raises(
        ValueError,
        match="Associated booking",
    ):
        determine_lifecycle_status(
            match,
            make_booking(id=200),
            now=NOW,
        )


def test_unexpected_booking_association_rejected():
    match = make_match()

    with pytest.raises(
        ValueError,
        match="Unexpected booking association",
    ):
        determine_lifecycle_status(
            match,
            make_booking(),
            now=NOW,
        )