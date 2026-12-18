"""Unit tests for the player profile ORM model."""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    String,
)

from app.db.models import PlayerProfile


def test_player_profile_table_name():
    assert PlayerProfile.__tablename__ == "player_profiles"


def test_player_profile_columns():
    assert set(PlayerProfile.__table__.columns.keys()) == {
        "player_id",
        "skill_level",
        "playing_preference",
        "availability_description",
        "bio",
        "discoverable",
        "created_at",
        "updated_at",
    }


def test_player_id_is_primary_key():
    column = PlayerProfile.__table__.c.player_id

    assert column.primary_key is True
    assert column.nullable is False


def test_player_profile_foreign_key():
    column = PlayerProfile.__table__.c.player_id

    foreign_key = next(iter(column.foreign_keys))

    assert foreign_key.target_fullname == "players.id"
    assert foreign_key.ondelete == "CASCADE"


def test_skill_level_column():
    column = PlayerProfile.__table__.c.skill_level

    assert isinstance(column.type, String)
    assert column.type.length == 20
    assert column.nullable is False


def test_playing_preference_column():
    column = PlayerProfile.__table__.c.playing_preference

    assert isinstance(column.type, String)
    assert column.type.length == 20
    assert column.nullable is False


def test_optional_profile_fields():
    columns = PlayerProfile.__table__.c

    assert columns.bio.nullable is True
    assert columns.bio.type.length == 500

    assert columns.availability_description.nullable is True
    assert columns.availability_description.type.length == 200


def test_profile_is_private_by_default():
    column = PlayerProfile.__table__.c.discoverable

    assert isinstance(column.type, Boolean)
    assert column.nullable is False
    assert column.default.arg is False

    assert str(column.server_default.arg) == "false"


def test_profile_timestamps_are_timezone_aware():
    columns = PlayerProfile.__table__.c

    for name in ("created_at", "updated_at"):
        column = columns[name]

        assert isinstance(column.type, DateTime)
        assert column.type.timezone is True
        assert column.nullable is False
        assert column.server_default is not None


def test_profile_check_constraints():
    constraints = {
        constraint.name
        for constraint in PlayerProfile.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }

    assert constraints == {
        "ck_player_profiles_skill_level",
        "ck_player_profiles_preference",
    }


def test_profile_does_not_duplicate_credentials():
    columns = set(PlayerProfile.__table__.columns.keys())

    assert not columns.intersection({
        "email",
        "password",
        "password_hash",
        "token_digest",
        "csrf_token",
    })