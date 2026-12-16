"""PostgreSQL integration tests for player profiles."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.models import Player, PlayerProfile


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)


@pytest.fixture
def player(db_session):
    """Create a fictional player inside the test transaction."""

    record = Player(
        email=f"profile-{uuid4().hex}@example.test",
        password_hash="fictional-test-hash",
        display_name="Profile Test Player",
        is_active=True,
    )

    db_session.add(record)
    db_session.flush()

    return record


def make_profile(player_id, **overrides):
    """Construct a valid player profile."""

    values = {
        "player_id": player_id,
        "skill_level": "intermediate",
        "playing_preference": "singles",
    }

    values.update(overrides)

    return PlayerProfile(**values)


def assert_integrity_error(
    db_session,
    record,
    sqlstate,
    constraint_name=None,
):
    """Verify PostgreSQL rejects an invalid record."""

    with pytest.raises(IntegrityError) as captured:
        with db_session.begin_nested():
            db_session.add(record)
            db_session.flush()

    original = captured.value.orig

    assert original.sqlstate == sqlstate

    if constraint_name is not None:
        assert (
            original.diag.constraint_name
            == constraint_name
        )


def test_valid_profile_persists(db_session, player):
    profile = make_profile(
        player.id,
        bio="Looking for recreational tennis partners.",
        availability_description="Weekend mornings",
        discoverable=True,
    )

    db_session.add(profile)
    db_session.flush()
    db_session.expire_all()

    stored = db_session.get(
        PlayerProfile,
        player.id,
    )

    assert stored is not None
    assert stored.skill_level == "intermediate"
    assert stored.playing_preference == "singles"
    assert stored.discoverable is True

    assert stored.bio == (
        "Looking for recreational tennis partners."
    )

    assert stored.availability_description == (
        "Weekend mornings"
    )


def test_profile_defaults_to_private(
    db_session,
    player,
):
    profile = make_profile(player.id)

    db_session.add(profile)
    db_session.flush()
    db_session.refresh(profile)

    assert profile.discoverable is False


def test_database_profile_privacy_default(
    db_session,
    player,
):
    """Verify the server default independently of ORM defaults."""

    from sqlalchemy import text

    discoverable = db_session.execute(
        text("""
            INSERT INTO player_profiles (
                player_id,
                skill_level,
                playing_preference
            )
            VALUES (
                :player_id,
                'beginner',
                'practice'
            )
            RETURNING discoverable
        """),
        {"player_id": player.id},
    ).scalar_one()

    assert discoverable is False


def test_optional_profile_fields_accept_null(
    db_session,
    player,
):
    profile = make_profile(
        player.id,
        bio=None,
        availability_description=None,
    )

    db_session.add(profile)
    db_session.flush()
    db_session.refresh(profile)

    assert profile.bio is None
    assert profile.availability_description is None


def test_duplicate_profile_rejected(
    db_session,
    player,
):
    original = make_profile(player.id)

    db_session.add(original)
    db_session.flush()

    # Remove the first object from the ORM identity map
    # so PostgreSQL, rather than the ORM, tests uniqueness.
    db_session.expunge(original)

    duplicate = make_profile(
        player.id,
        skill_level="advanced",
    )

    assert_integrity_error(
        db_session,
        duplicate,
        "23505",
        "player_profiles_pkey",
    )


@pytest.mark.parametrize(
    "skill_level",
    ["expert", "invalid", ""],
)
def test_invalid_skill_level_rejected(
    db_session,
    player,
    skill_level,
):
    profile = make_profile(
        player.id,
        skill_level=skill_level,
    )

    assert_integrity_error(
        db_session,
        profile,
        "23514",
        "ck_player_profiles_skill_level",
    )


@pytest.mark.parametrize(
    "preference",
    ["basketball", "invalid", ""],
)
def test_invalid_playing_preference_rejected(
    db_session,
    player,
    preference,
):
    profile = make_profile(
        player.id,
        playing_preference=preference,
    )

    assert_integrity_error(
        db_session,
        profile,
        "23514",
        "ck_player_profiles_preference",
    )


def test_unknown_player_rejected(db_session):
    missing_id = -1

    assert db_session.get(
        Player,
        missing_id,
    ) is None

    profile = make_profile(missing_id)

    assert_integrity_error(
        db_session,
        profile,
        "23503",
    )


def test_profile_timestamps_are_timezone_aware(
    db_session,
    player,
):
    profile = make_profile(player.id)

    db_session.add(profile)
    db_session.flush()
    db_session.refresh(profile)

    assert profile.created_at.utcoffset() is not None
    assert profile.updated_at.utcoffset() is not None


def test_profile_preferences_can_be_updated(
    db_session,
    player,
):
    profile = make_profile(player.id)

    db_session.add(profile)
    db_session.flush()

    profile.skill_level = "advanced"
    profile.playing_preference = "doubles"
    profile.discoverable = True

    db_session.flush()
    db_session.expire_all()

    stored = db_session.get(
        PlayerProfile,
        player.id,
    )

    assert stored.skill_level == "advanced"
    assert stored.playing_preference == "doubles"
    assert stored.discoverable is True


def test_profile_discoverability_can_be_disabled(
    db_session,
    player,
):
    profile = make_profile(
        player.id,
        discoverable=True,
    )

    db_session.add(profile)
    db_session.flush()

    profile.discoverable = False

    db_session.flush()
    db_session.refresh(profile)

    assert profile.discoverable is False


def test_profile_deleted_with_player(
    db_session,
    player,
):
    profile = make_profile(player.id)

    db_session.add(profile)
    db_session.flush()

    player_id = player.id

    db_session.delete(player)
    db_session.flush()
    db_session.expire_all()

    stored = db_session.scalar(
        select(PlayerProfile.player_id).where(
            PlayerProfile.player_id == player_id
        )
    )

    assert stored is None


def test_failed_profile_insert_preserves_transaction(
    db_session,
    player,
):
    invalid = make_profile(
        player.id,
        skill_level="invalid",
    )

    assert_integrity_error(
        db_session,
        invalid,
        "23514",
        "ck_player_profiles_skill_level",
    )

    valid = make_profile(player.id)

    db_session.add(valid)
    db_session.flush()

    assert db_session.get(
        PlayerProfile,
        player.id,
    ) is not None