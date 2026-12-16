"""Unit tests for the match request ORM model."""

import pytest

from sqlalchemy import CheckConstraint, DateTime
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex

from app.db.models import MatchRequest


def test_match_request_table_name():
    assert MatchRequest.__tablename__ == "match_requests"


def test_match_request_columns():
    assert set(MatchRequest.__table__.columns.keys()) == {
        "id",
        "sender_id",
        "recipient_id",
        "booking_id",
        "playing_preference",
        "message",
        "status",
        "created_at",
        "updated_at",
        "responded_at",
        "cancelled_at",
        "completed_at",
        "expired_at",
    }


@pytest.mark.parametrize(
    "column_name,target",
    [
        ("sender_id", "players.id"),
        ("recipient_id", "players.id"),
        ("booking_id", "community_bookings.id"),
    ],
)
def test_match_foreign_keys(column_name, target):
    column = MatchRequest.__table__.c[column_name]

    foreign_key = next(iter(column.foreign_keys))

    assert foreign_key.target_fullname == target
    assert foreign_key.ondelete == "RESTRICT"


def test_match_participants_are_required():
    columns = MatchRequest.__table__.c

    assert columns.sender_id.nullable is False
    assert columns.recipient_id.nullable is False


def test_booking_association_is_optional():
    assert MatchRequest.__table__.c.booking_id.nullable is True


def test_match_message_is_optional_and_bounded():
    column = MatchRequest.__table__.c.message

    assert column.nullable is True
    assert column.type.length == 500


def test_match_status_defaults_to_pending():
    column = MatchRequest.__table__.c.status

    assert column.default.arg == "pending"
    assert column.server_default.arg == "pending"
    assert column.nullable is False


@pytest.mark.parametrize(
    "column_name",
    [
        "created_at",
        "updated_at",
        "responded_at",
        "cancelled_at",
        "completed_at",
        "expired_at",
    ],
)
def test_match_timestamps_are_timezone_aware(column_name):
    column = MatchRequest.__table__.c[column_name]

    assert isinstance(column.type, DateTime)
    assert column.type.timezone is True


def test_match_lifecycle_timestamp_nullability():
    columns = MatchRequest.__table__.c

    assert columns.created_at.nullable is False
    assert columns.updated_at.nullable is False
    assert columns.responded_at.nullable is True
    assert columns.cancelled_at.nullable is True
    assert columns.completed_at.nullable is True
    assert columns.expired_at.nullable is True


def test_match_check_constraints():
    constraints = {
        constraint.name
        for constraint in MatchRequest.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }

    assert constraints == {
        "ck_match_requests_distinct_players",
        "ck_match_requests_preference",
        "ck_match_requests_status",
        "ck_match_requests_state_timestamps",
        "ck_match_requests_response_time",
        "ck_match_requests_cancel_time",
        "ck_match_requests_event_order",
        "ck_match_requests_completion_time",
        "ck_match_requests_completion_order",
        "ck_match_requests_expiration_time",
        "ck_match_requests_expiration_order",
    }


def get_index(name):
    return next(
        index
        for index in MatchRequest.__table__.indexes
        if index.name == name
    )


def test_active_pair_index_is_unique():
    index = get_index(
        "uq_match_requests_active_pair"
    )

    assert index.unique is True


def test_active_pair_index_is_bidirectional():
    index = get_index(
        "uq_match_requests_active_pair"
    )

    sql = str(
        CreateIndex(index).compile(
            dialect=postgresql.dialect()
        )
    ).lower()

    assert "least(sender_id, recipient_id)" in sql
    assert "greatest(sender_id, recipient_id)" in sql

    assert "where" in sql
    assert "'pending'" in sql
    assert "'accepted'" in sql


def test_active_booking_index_is_unique():
    index = get_index(
        "uq_match_requests_active_booking"
    )

    assert index.unique is True


def test_active_booking_index_is_partial():
    index = get_index(
        "uq_match_requests_active_booking"
    )

    sql = str(
        CreateIndex(index).compile(
            dialect=postgresql.dialect()
        )
    ).lower()

    assert "booking_id is not null" in sql
    assert "'pending'" in sql
    assert "'accepted'" in sql


@pytest.mark.parametrize(
    "name",
    [
        "uq_match_requests_active_pair",
        "uq_match_requests_active_booking",
    ],
)
def test_terminal_statuses_excluded_from_active_indexes(name):
    index = get_index(name)

    sql = str(
        CreateIndex(index).compile(
            dialect=postgresql.dialect()
        )
    ).lower()

    predicate = sql.split("where", 1)[1]

    assert "'pending'" in predicate
    assert "'accepted'" in predicate

    for status in (
        "declined",
        "cancelled",
        "completed",
        "expired",
    ):
        assert f"'{status}'" not in predicate