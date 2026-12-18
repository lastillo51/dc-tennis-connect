"""Unit tests for the authentication session ORM model."""

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    UniqueConstraint,
)

from app.db.base import Base
from app.db.models import PlayerSession


def test_session_table_registered():
    assert "player_sessions" in Base.metadata.tables


def test_session_table_name():
    assert PlayerSession.__tablename__ == "player_sessions"


def test_expected_session_columns():
    columns = PlayerSession.__table__.columns

    assert set(columns.keys()) == {
        "id",
        "player_id",
        "token_digest",
        "csrf_token",
        "created_at",
        "expires_at",
        "revoked_at",
    }


def test_session_required_columns():
    columns = PlayerSession.__table__.columns

    for name in (
        "player_id",
        "token_digest",
        "csrf_token",
        "created_at",
        "expires_at",
    ):
        assert columns[name].nullable is False

    assert columns["revoked_at"].nullable is True


def test_session_digest_storage_length():
    column = PlayerSession.__table__.columns[
        "token_digest"
    ]

    assert column.type.length == 64


def test_session_timestamps_are_timezone_aware():
    columns = PlayerSession.__table__.columns

    for name in (
        "created_at",
        "expires_at",
        "revoked_at",
    ):
        assert isinstance(
            columns[name].type,
            DateTime,
        )

        assert columns[name].type.timezone is True


def test_session_player_foreign_key():
    foreign_keys = (
        PlayerSession.__table__
        .columns["player_id"]
        .foreign_keys
    )

    assert len(foreign_keys) == 1

    foreign_key = next(iter(foreign_keys))

    assert foreign_key.target_fullname == "players.id"
    assert foreign_key.ondelete == "CASCADE"


def test_session_token_digest_unique_constraint():
    constraints = PlayerSession.__table__.constraints

    assert any(
        isinstance(constraint, UniqueConstraint)
        and constraint.name
        == "uq_player_sessions_token_digest"
        and set(constraint.columns.keys())
        == {"token_digest"}
        for constraint in constraints
    )


def test_session_check_constraints():
    names = {
        constraint.name
        for constraint in PlayerSession.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }

    assert {
        "ck_player_sessions_digest_length",
        "ck_player_sessions_expiration",
        "ck_player_sessions_revocation",
    } <= names


def test_session_indexes():
    names = {
        index.name
        for index in PlayerSession.__table__.indexes
    }

    assert {
        "ix_player_sessions_player_id",
        "ix_player_sessions_expires_at",
    } <= names