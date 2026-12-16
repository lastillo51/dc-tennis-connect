"""Unit tests for player profile API schemas."""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.api.schemas.player_profile import (
    PlayerDiscoveryResponse,
    PlayerProfileResponse,
    PlayerProfileUpdate,
    PlayingPreference,
    PublicPlayerProfile,
    SkillLevel,
)


def valid_payload(**overrides):
    data = {
        "skill_level": "intermediate",
        "playing_preference": "singles",
    }

    data.update(overrides)

    return data


def test_valid_profile_update():
    profile = PlayerProfileUpdate(
        **valid_payload()
    )

    assert profile.skill_level == SkillLevel.INTERMEDIATE

    assert (
        profile.playing_preference
        == PlayingPreference.SINGLES
    )


def test_profile_private_by_default():
    profile = PlayerProfileUpdate(
        **valid_payload()
    )

    assert profile.discoverable is False


def test_optional_fields_default_to_none():
    profile = PlayerProfileUpdate(
        **valid_payload()
    )

    assert profile.bio is None
    assert profile.availability_description is None


@pytest.mark.parametrize(
    "skill",
    ["beginner", "intermediate", "advanced"],
)
def test_supported_skill_levels(skill):
    profile = PlayerProfileUpdate(
        **valid_payload(skill_level=skill)
    )

    assert profile.skill_level.value == skill


@pytest.mark.parametrize(
    "preference",
    ["singles", "doubles", "practice", "any"],
)
def test_supported_preferences(preference):
    profile = PlayerProfileUpdate(
        **valid_payload(
            playing_preference=preference
        )
    )

    assert (
        profile.playing_preference.value
        == preference
    )


@pytest.mark.parametrize(
    "skill",
    ["expert", "invalid", ""],
)
def test_invalid_skill_rejected(skill):
    with pytest.raises(ValidationError):
        PlayerProfileUpdate(
            **valid_payload(skill_level=skill)
        )


@pytest.mark.parametrize(
    "preference",
    ["invalid", "basketball", ""],
)
def test_invalid_preference_rejected(preference):
    with pytest.raises(ValidationError):
        PlayerProfileUpdate(
            **valid_payload(
                playing_preference=preference
            )
        )


def test_optional_text_trimmed():
    profile = PlayerProfileUpdate(
        **valid_payload(
            bio="  Practice partner wanted.  ",
            availability_description="  Weekends  ",
        )
    )

    assert profile.bio == "Practice partner wanted."

    assert profile.availability_description == "Weekends"


def test_blank_optional_text_normalized():
    profile = PlayerProfileUpdate(
        **valid_payload(
            bio="   ",
            availability_description="\t ",
        )
    )

    assert profile.bio is None
    assert profile.availability_description is None


@pytest.mark.parametrize(
    "field,length",
    [
        ("bio", 501),
        ("availability_description", 201),
    ],
)
def test_oversized_text_rejected(field, length):
    with pytest.raises(ValidationError):
        PlayerProfileUpdate(
            **valid_payload(
                **{field: "x" * length}
            )
        )


@pytest.mark.parametrize(
    "field,length",
    [
        ("bio", 500),
        ("availability_description", 200),
    ],
)
def test_maximum_text_length_accepted(field, length):
    profile = PlayerProfileUpdate(
        **valid_payload(
            **{field: "x" * length}
        )
    )

    assert len(getattr(profile, field)) == length


@pytest.mark.parametrize(
    "field,value",
    [
        ("player_id", 99),
        ("email", "other@example.test"),
        ("password_hash", "invalid"),
        ("is_active", True),
        ("created_at", "2026-01-01"),
        ("updated_at", "2026-01-01"),
        ("display_name", "Another Player"),
    ],
)
def test_protected_fields_rejected(field, value):
    with pytest.raises(ValidationError):
        PlayerProfileUpdate(
            **valid_payload(
                **{field: value}
            )
        )


@pytest.mark.parametrize(
    "value",
    ["true", "false", 1, 0, None],
)
def test_discoverability_requires_boolean(value):
    with pytest.raises(ValidationError):
        PlayerProfileUpdate(
            **valid_payload(discoverable=value)
        )


@pytest.mark.parametrize(
    "field",
    ["skill_level", "playing_preference"],
)
def test_required_profile_fields(field):
    payload = valid_payload()

    del payload[field]

    with pytest.raises(ValidationError):
        PlayerProfileUpdate(**payload)


def public_profile():
    return PublicPlayerProfile(
        player_id=1,
        display_name="Fictional Player",
        skill_level="intermediate",
        playing_preference="singles",
        availability_description=None,
        bio=None,
    )


def test_public_response_field_allowlist():
    profile = public_profile()

    assert set(profile.model_dump()) == {
        "player_id",
        "display_name",
        "skill_level",
        "playing_preference",
        "availability_description",
        "bio",
    }


def test_owner_response_includes_visibility():
    now = datetime.now(timezone.utc)

    profile = PlayerProfileResponse(
        **public_profile().model_dump(),
        discoverable=False,
        created_at=now,
        updated_at=now,
    )

    assert profile.discoverable is False

    assert profile.created_at == now


def test_discovery_response_structure():
    response = PlayerDiscoveryResponse(
        items=[public_profile()],
        total=1,
        limit=20,
        offset=0,
        has_more=False,
    )

    assert response.total == 1
    assert len(response.items) == 1
    assert response.has_more is False


@pytest.mark.parametrize(
    "limit",
    [0, 51],
)
def test_invalid_response_page_size(limit):
    with pytest.raises(ValidationError):
        PlayerDiscoveryResponse(
            items=[],
            total=0,
            limit=limit,
            offset=0,
            has_more=False,
        )


@pytest.mark.parametrize(
    "offset",
    [-1, 10001],
)
def test_invalid_response_offset(offset):
    with pytest.raises(ValidationError):
        PlayerDiscoveryResponse(
            items=[],
            total=0,
            limit=20,
            offset=offset,
            has_more=False,
        )