"""PostgreSQL integration tests for match coordination."""

import os
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.api.schemas.match import MatchRequestCreate
from app.api.services.match_service import (
    MatchConflict,
    MatchForbidden,
    MatchNotFound,
    accept_match,
    associate_booking,
    cancel_match,
    create_match,
    decline_match,
    flush_match,
    get_match,
    list_matches,
)
from app.api.services.scheduling_service import (
    SchedulingConflict,
    cancel_booking,
    create_booking,
)
from app.db.models import (
    CommunityBooking,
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
def match_data(db_session):
    data = build_scheduling_data(db_session)

    third = Player(
        email=f"match-service-{uuid4().hex}@example.test",
        password_hash="fictional-test-hash",
        display_name="Third Match Player",
        is_active=True,
    )

    db_session.add(third)
    db_session.flush()

    data["third_player_id"] = third.id

    for player_id in (
        data["player_one_id"],
        data["player_two_id"],
        third.id,
    ):
        db_session.add(
            PlayerProfile(
                player_id=player_id,
                skill_level="intermediate",
                playing_preference="singles",
                discoverable=True,
            )
        )

    db_session.flush()

    return data


def invite(db, data, **overrides):
    payload = {
        "recipient_id": data["player_two_id"],
        "playing_preference": "singles",
    }

    payload.update(overrides)

    return create_match(
        db,
        player_id=data["player_one_id"],
        data=MatchRequestCreate(**payload),
        now=data["now"],
    )


def make_booking(db, data, **overrides):
    values = {
        "player_id": data["player_one_id"],
        "court_unit_id": data["unit_one_id"],
        "starts_at": data["starts_at"],
        "now": data["now"],
    }

    values.update(overrides)

    return create_booking(db, **values)


def accept(db, data, match_id):
    return accept_match(
        db,
        player_id=data["player_two_id"],
        match_id=match_id,
        now=data["now"],
    )


def test_create_invitation(db_session, match_data):
    result = invite(db_session, match_data)

    assert result.status == "pending"
    assert result.booking is None
    assert result.sender.player_id == (
        match_data["player_one_id"]
    )


def test_self_invitation_rejected(db_session, match_data):
    with pytest.raises(MatchConflict):
        invite(
            db_session,
            match_data,
            recipient_id=match_data["player_one_id"],
        )


def test_private_recipient_rejected(db_session, match_data):
    profile = db_session.get(
        PlayerProfile,
        match_data["player_two_id"],
    )

    profile.discoverable = False
    db_session.flush()

    with pytest.raises(MatchNotFound):
        invite(db_session, match_data)


def test_inactive_recipient_rejected(db_session, match_data):
    player = db_session.get(
        Player,
        match_data["player_two_id"],
    )

    player.is_active = False
    db_session.flush()

    with pytest.raises(MatchNotFound):
        invite(db_session, match_data)


def test_duplicate_invitation_rejected(db_session, match_data):
    invite(db_session, match_data)

    with pytest.raises(MatchConflict):
        invite(db_session, match_data)


def test_reverse_invitation_rejected(db_session, match_data):
    invite(db_session, match_data)

    with pytest.raises(MatchConflict):
        create_match(
            db_session,
            player_id=match_data["player_two_id"],
            data=MatchRequestCreate(
                recipient_id=match_data["player_one_id"],
                playing_preference="singles",
            ),
            now=match_data["now"],
        )


def test_recipient_can_accept(db_session, match_data):
    match = invite(db_session, match_data)

    result = accept(
        db_session,
        match_data,
        match.id,
    )

    assert result.status == "accepted"
    assert result.responded_at is not None


def test_sender_cannot_accept(db_session, match_data):
    match = invite(db_session, match_data)

    with pytest.raises(MatchForbidden):
        accept_match(
            db_session,
            player_id=match_data["player_one_id"],
            match_id=match.id,
            now=match_data["now"],
        )


def test_recipient_can_decline(db_session, match_data):
    match = invite(db_session, match_data)

    result = decline_match(
        db_session,
        player_id=match_data["player_two_id"],
        match_id=match.id,
        now=match_data["now"],
    )

    assert result.status == "declined"


def test_sender_cannot_decline(db_session, match_data):
    match = invite(db_session, match_data)

    with pytest.raises(MatchForbidden):
        decline_match(
            db_session,
            player_id=match_data["player_one_id"],
            match_id=match.id,
            now=match_data["now"],
        )


def test_sender_can_withdraw(db_session, match_data):
    match = invite(db_session, match_data)

    result = cancel_match(
        db_session,
        player_id=match_data["player_one_id"],
        match_id=match.id,
        now=match_data["now"],
    )

    assert result.status == "cancelled"


def test_recipient_cannot_withdraw_pending(
    db_session,
    match_data,
):
    match = invite(db_session, match_data)

    with pytest.raises(MatchForbidden):
        cancel_match(
            db_session,
            player_id=match_data["player_two_id"],
            match_id=match.id,
            now=match_data["now"],
        )


@pytest.mark.parametrize(
    "actor",
    ["player_one_id", "player_two_id"],
)
def test_either_participant_can_cancel_accepted(
    db_session,
    match_data,
    actor,
):
    match = invite(db_session, match_data)
    accept(db_session, match_data, match.id)

    result = cancel_match(
        db_session,
        player_id=match_data[actor],
        match_id=match.id,
        now=match_data["now"],
    )

    assert result.status == "cancelled"


@pytest.mark.parametrize(
    "operation",
    [get_match, accept_match, decline_match, cancel_match],
)
def test_unrelated_player_rejected(
    db_session,
    match_data,
    operation,
):
    match = invite(db_session, match_data)

    with pytest.raises(MatchNotFound):
        operation(
            db_session,
            player_id=match_data["third_player_id"],
            match_id=match.id,
            now=match_data["now"],
        )


def test_other_players_booking_rejected(
    db_session,
    match_data,
):
    booking = make_booking(
        db_session,
        match_data,
        player_id=match_data["player_two_id"],
    )

    with pytest.raises(MatchForbidden):
        invite(
            db_session,
            match_data,
            booking_id=booking.id,
        )


def test_cancelled_booking_rejected(db_session, match_data):
    booking = make_booking(db_session, match_data)

    cancel_booking(
        db_session,
        player_id=match_data["player_one_id"],
        booking_id=booking.id,
        now=match_data["now"],
    )

    with pytest.raises(MatchConflict):
        invite(
            db_session,
            match_data,
            booking_id=booking.id,
        )


def test_past_booking_rejected(db_session, match_data):
    booking = make_booking(db_session, match_data)

    with pytest.raises(MatchConflict):
        create_match(
            db_session,
            player_id=match_data["player_one_id"],
            data=MatchRequestCreate(
                recipient_id=match_data["player_two_id"],
                playing_preference="singles",
                booking_id=booking.id,
            ),
            now=match_data["starts_at"],
        )


def test_acceptance_creates_no_extra_booking(
    db_session,
    match_data,
):
    booking = make_booking(db_session, match_data)

    match = invite(
        db_session,
        match_data,
        booking_id=booking.id,
    )

    before = db_session.scalar(
        select(func.count()).select_from(CommunityBooking)
    )

    result = accept(db_session, match_data, match.id)

    after = db_session.scalar(
        select(func.count()).select_from(CommunityBooking)
    )

    assert result.status == "accepted"
    assert before == after


def test_recipient_booking_conflict(
    db_session,
    match_data,
):
    booking = make_booking(db_session, match_data)

    make_booking(
        db_session,
        match_data,
        player_id=match_data["player_two_id"],
        court_unit_id=match_data["unit_two_id"],
    )

    match = invite(
        db_session,
        match_data,
        booking_id=booking.id,
    )

    with pytest.raises(
        MatchConflict,
        match="overlapping booking",
    ):
        accept(db_session, match_data, match.id)


def test_accepted_match_blocks_new_booking(
    db_session,
    match_data,
):
    booking = make_booking(db_session, match_data)

    match = invite(
        db_session,
        match_data,
        booking_id=booking.id,
    )

    accept(db_session, match_data, match.id)

    with pytest.raises(
        SchedulingConflict,
        match="overlapping accepted match",
    ):
        make_booking(
            db_session,
            match_data,
            player_id=match_data["player_two_id"],
            court_unit_id=match_data["unit_two_id"],
        )


def test_adjacent_booking_allowed(db_session, match_data):
    booking = make_booking(db_session, match_data)

    match = invite(
        db_session,
        match_data,
        booking_id=booking.id,
    )

    accept(db_session, match_data, match.id)

    adjacent = make_booking(
        db_session,
        match_data,
        player_id=match_data["player_two_id"],
        court_unit_id=match_data["unit_two_id"],
        starts_at=booking.ends_at,
    )

    assert adjacent.starts_at == booking.ends_at


def test_booking_cancellation_cancels_match(
    db_session,
    match_data,
):
    booking = make_booking(db_session, match_data)

    match = invite(
        db_session,
        match_data,
        booking_id=booking.id,
    )

    accept(db_session, match_data, match.id)

    cancel_booking(
        db_session,
        player_id=match_data["player_one_id"],
        booking_id=booking.id,
        now=match_data["now"],
    )

    stored = db_session.get(MatchRequest, match.id)

    assert stored.status == "cancelled"
    assert stored.cancelled_at is not None


def test_match_cancellation_preserves_booking(
    db_session,
    match_data,
):
    booking = make_booking(db_session, match_data)

    match = invite(
        db_session,
        match_data,
        booking_id=booking.id,
    )

    accept(db_session, match_data, match.id)

    cancel_match(
        db_session,
        player_id=match_data["player_two_id"],
        match_id=match.id,
        now=match_data["now"],
    )

    stored = db_session.get(
        CommunityBooking,
        booking.id,
    )

    assert stored.status == "confirmed"


def test_sender_can_associate_booking(
    db_session,
    match_data,
):
    match = invite(db_session, match_data)
    booking = make_booking(db_session, match_data)

    result = associate_booking(
        db_session,
        player_id=match_data["player_one_id"],
        match_id=match.id,
        booking_id=booking.id,
        now=match_data["now"],
    )

    assert result.booking.booking_id == booking.id


def test_recipient_cannot_associate_booking(
    db_session,
    match_data,
):
    match = invite(db_session, match_data)
    booking = make_booking(db_session, match_data)

    with pytest.raises(MatchForbidden):
        associate_booking(
            db_session,
            player_id=match_data["player_two_id"],
            match_id=match.id,
            booking_id=booking.id,
            now=match_data["now"],
        )


def test_accepted_match_association_checks_conflicts(
    db_session,
    match_data,
):
    match = invite(db_session, match_data)
    accept(db_session, match_data, match.id)

    booking = make_booking(db_session, match_data)

    make_booking(
        db_session,
        match_data,
        player_id=match_data["player_two_id"],
        court_unit_id=match_data["unit_two_id"],
    )

    with pytest.raises(MatchConflict):
        associate_booking(
            db_session,
            player_id=match_data["player_one_id"],
            match_id=match.id,
            booking_id=booking.id,
            now=match_data["now"],
        )


def test_completed_match_releases_pair(
    db_session,
    match_data,
):
    booking = make_booking(db_session, match_data)

    match = invite(
        db_session,
        match_data,
        booking_id=booking.id,
    )

    accept(db_session, match_data, match.id)

    replacement = create_match(
        db_session,
        player_id=match_data["player_one_id"],
        data=MatchRequestCreate(
            recipient_id=match_data["player_two_id"],
            playing_preference="singles",
        ),
        now=booking.ends_at,
    )

    stored = db_session.get(MatchRequest, match.id)

    assert stored.status == "completed"
    assert replacement.id != match.id


def test_expired_invitation_cannot_be_accepted(
    db_session,
    match_data,
):
    match = invite(db_session, match_data)

    with pytest.raises(MatchConflict):
        accept_match(
            db_session,
            player_id=match_data["player_two_id"],
            match_id=match.id,
            now=match_data["now"] + timedelta(days=7),
        )


def test_expired_invitation_releases_pair(
    db_session,
    match_data,
):
    match = invite(db_session, match_data)

    replacement = create_match(
        db_session,
        player_id=match_data["player_one_id"],
        data=MatchRequestCreate(
            recipient_id=match_data["player_two_id"],
            playing_preference="singles",
        ),
        now=match_data["now"] + timedelta(days=7),
    )

    assert replacement.id != match.id

    stored = db_session.get(MatchRequest, match.id)

    assert stored.status == "expired"


def test_match_history_is_participant_only(
    db_session,
    match_data,
):
    match = invite(db_session, match_data)

    for actor in ("player_one_id", "player_two_id"):
        result = list_matches(
            db_session,
            player_id=match_data[actor],
            now=match_data["now"],
        )

        assert match.id in {
            item.id for item in result.items
        }

    unrelated = list_matches(
        db_session,
        player_id=match_data["third_player_id"],
        now=match_data["now"],
    )

    assert unrelated.items == []


def test_database_duplicate_match_rolls_back(
    db_session,
    match_data,
):
    """Verify database uniqueness and transaction recovery."""

    original = invite(
        db_session,
        match_data,
    )

    with pytest.raises(
        MatchConflict,
        match="active invitation already exists",
    ):
        with db_session.begin_nested():
            duplicate = MatchRequest(
                sender_id=match_data["player_one_id"],
                recipient_id=match_data["player_two_id"],
                playing_preference="singles",
                status="pending",
            )

            db_session.add(duplicate)

            flush_match(db_session)

    count = db_session.scalar(
        select(func.count())
        .select_from(MatchRequest)
        .where(
            MatchRequest.sender_id
            == match_data["player_one_id"],
            MatchRequest.recipient_id
            == match_data["player_two_id"],
        )
    )

    assert count == 1

    stored = db_session.get(
        MatchRequest,
        original.id,
    )

    assert stored.status == "pending"

    result = invite(
        db_session,
        match_data,
        recipient_id=match_data["third_player_id"],
    )

    assert result.status == "pending"
    assert result.id != original.id


def test_sender_cannot_associate_foreign_booking(
    db_session,
    match_data,
):
    match = invite(
        db_session,
        match_data,
    )

    booking = make_booking(
        db_session,
        match_data,
        player_id=match_data["player_two_id"],
    )

    with pytest.raises(
        MatchForbidden,
        match="Booking belongs to another player",
    ):
        associate_booking(
            db_session,
            player_id=match_data["player_one_id"],
            match_id=match.id,
            booking_id=booking.id,
            now=match_data["now"],
        )

    stored = db_session.get(
        MatchRequest,
        match.id,
    )

    assert stored.booking_id is None
    assert stored.status == "pending"