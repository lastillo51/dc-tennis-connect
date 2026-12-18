"""Unit tests for match coordination schemas."""

import pytest
from pydantic import ValidationError

from app.api.schemas.match import (
    MatchBookingUpdate,
    MatchParticipant,
    MatchRequestCreate,
)


def payload(**overrides):
    values = {
        "recipient_id": 20,
        "playing_preference": "singles",
    }

    values.update(overrides)

    return values


def test_valid_match_request():
    request = MatchRequestCreate(
        **payload(
            booking_id=100,
            message="Practice session?",
        )
    )

    assert request.recipient_id == 20
    assert request.booking_id == 100
    assert request.message == "Practice session?"


def test_booking_is_optional():
    request = MatchRequestCreate(**payload())

    assert request.booking_id is None


def test_message_is_optional():
    request = MatchRequestCreate(**payload())

    assert request.message is None


def test_message_is_trimmed():
    request = MatchRequestCreate(
        **payload(message="  Practice?  ")
    )

    assert request.message == "Practice?"


def test_blank_message_normalized():
    request = MatchRequestCreate(
        **payload(message="   ")
    )

    assert request.message is None


def test_oversized_message_rejected():
    with pytest.raises(ValidationError):
        MatchRequestCreate(
            **payload(message="x" * 501)
        )


@pytest.mark.parametrize(
    "value",
    [0, -1, True, "20", 2147483648],
)
def test_invalid_recipient_identifier(value):
    with pytest.raises(ValidationError):
        MatchRequestCreate(
            **payload(recipient_id=value)
        )


@pytest.mark.parametrize(
    "value",
    [0, -1, True, "100", 2147483648],
)
def test_invalid_booking_identifier(value):
    with pytest.raises(ValidationError):
        MatchRequestCreate(
            **payload(booking_id=value)
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("sender_id", 1),
        ("status", "accepted"),
        ("responded_at", "2026-12-09"),
        ("cancelled_at", "2026-12-09"),
        ("completed_at", "2026-12-09"),
        ("expired_at", "2026-12-09"),
        ("player_id", 1),
    ],
)
def test_protected_match_fields_rejected(field, value):
    with pytest.raises(ValidationError):
        MatchRequestCreate(
            **payload(**{field: value})
        )


@pytest.mark.parametrize(
    "preference",
    ["singles", "doubles", "practice", "any"],
)
def test_valid_playing_preferences(preference):
    request = MatchRequestCreate(
        **payload(
            playing_preference=preference
        )
    )

    assert request.playing_preference.value == preference


def test_invalid_playing_preference_rejected():
    with pytest.raises(ValidationError):
        MatchRequestCreate(
            **payload(
                playing_preference="invalid"
            )
        )


def test_valid_booking_update():
    request = MatchBookingUpdate(
        booking_id=100,
    )

    assert request.booking_id == 100


def test_booking_update_rejects_protected_fields():
    with pytest.raises(ValidationError):
        MatchBookingUpdate(
            booking_id=100,
            sender_id=1,
        )


def test_participant_response_allowlist():
    participant = MatchParticipant(
        player_id=1,
        display_name="Fictional Player",
    )

    assert set(participant.model_dump()) == {
        "player_id",
        "display_name",
    }