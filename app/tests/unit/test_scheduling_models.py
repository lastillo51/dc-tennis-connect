"""Unit tests for scheduling ORM models."""

from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import configure_mappers

from app.db.base import Base
from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    Player,
)


def test_scheduling_models_registered():
    expected = {
        "court_units",
        "players",
        "community_bookings",
    }

    assert expected <= set(Base.metadata.tables)


def test_scheduling_relationships_configure():
    configure_mappers()

    assert Court.units.property.mapper.class_ is CourtUnit
    assert CourtUnit.court.property.mapper.class_ is Court
    assert Player.bookings.property.mapper.class_ is CommunityBooking

    assert (
        CommunityBooking.player.property.mapper.class_
        is Player
    )

    assert (
        CommunityBooking.court_unit.property.mapper.class_
        is CourtUnit
    )


def test_player_email_is_required():
    columns = Player.__table__.columns

    assert columns["email"].nullable is False
    assert columns["email"].type.length == 254


def test_player_email_uniqueness_constraint_exists():
    constraints = {
        constraint.name
        for constraint in Player.__table__.constraints
    }

    assert "uq_players_email" in constraints


def test_player_password_hash_is_required():
    columns = Player.__table__.columns

    assert columns["password_hash"].nullable is False
    assert "password" not in columns


def test_court_unit_constraints_exist():
    constraints = {
        constraint.name
        for constraint in CourtUnit.__table__.constraints
    }

    assert {
        "uq_court_units_facility_number",
        "ck_court_units_number_positive",
    } <= constraints


def test_court_unit_references_facility():
    foreign_keys = CourtUnit.__table__.columns[
        "court_id"
    ].foreign_keys

    assert any(
        key.target_fullname == "courts.id"
        and key.ondelete == "RESTRICT"
        for key in foreign_keys
    )


def test_booking_references_player_and_court_unit():
    columns = CommunityBooking.__table__.columns

    player_keys = columns["player_id"].foreign_keys
    unit_keys = columns["court_unit_id"].foreign_keys

    assert any(
        key.target_fullname == "players.id"
        for key in player_keys
    )

    assert any(
        key.target_fullname == "court_units.id"
        for key in unit_keys
    )


def test_booking_timestamps_are_timezone_aware():
    columns = CommunityBooking.__table__.columns

    for name in (
        "starts_at",
        "ends_at",
        "created_at",
        "cancelled_at",
    ):
        column_type = columns[name].type

        assert isinstance(column_type, DateTime)
        assert column_type.timezone is True


def test_booking_cancellation_timestamp_is_nullable():
    columns = CommunityBooking.__table__.columns

    assert columns["cancelled_at"].nullable is True


def test_booking_check_constraints_exist():
    constraints = {
        constraint.name
        for constraint in CommunityBooking.__table__.constraints
    }

    assert {
        "ck_bookings_valid_time_range",
        "ck_bookings_valid_status",
        "ck_bookings_cancellation_state",
    } <= constraints


def test_booking_overlap_constraint_exists():
    constraints = [
        constraint
        for constraint in CommunityBooking.__table__.constraints
        if isinstance(constraint, ExcludeConstraint)
    ]

    assert any(
        constraint.name == "ex_bookings_no_court_overlap"
        for constraint in constraints
    )