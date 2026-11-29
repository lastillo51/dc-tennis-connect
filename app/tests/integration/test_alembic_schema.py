"""Read-only PostgreSQL migration verification tests."""

import os

import pytest
from sqlalchemy import inspect, text


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to enable PostgreSQL integration tests",
)


EXPECTED_REVISION = "20f108aa0b87"


# ---------------------------------------------------------
# Database fixture
# ---------------------------------------------------------

@pytest.fixture(scope="module")
def db_engine():
    """Provide the lazily initialized SQLAlchemy engine."""

    from app.db.session import get_engine

    engine = get_engine()

    try:
        yield engine
    finally:
        engine.dispose()


# ---------------------------------------------------------
# Alembic revision and table verification
# ---------------------------------------------------------

def test_alembic_version_table_exists(db_engine):
    """Verify the Alembic version table exists."""

    inspector = inspect(db_engine)

    assert "alembic_version" in inspector.get_table_names()


def test_expected_application_tables_exist(db_engine):
    """Verify the expected application tables exist."""

    inspector = inspect(db_engine)

    tables = set(inspector.get_table_names())

    assert {"courts", "court_sources"} <= tables


def test_database_revision_matches_expected(db_engine):
    """Verify PostgreSQL is at the latest migration revision."""

    with db_engine.connect() as connection:
        revision = connection.execute(
            text(
                "SELECT version_num FROM alembic_version"
            )
        ).scalar_one()

    assert revision == EXPECTED_REVISION


# ---------------------------------------------------------
# Foreign key and uniqueness constraints
# ---------------------------------------------------------

def test_court_source_foreign_key_exists(db_engine):
    """Verify court sources reference courts."""

    inspector = inspect(db_engine)

    foreign_keys = inspector.get_foreign_keys(
        "court_sources"
    )

    assert any(
        key["referred_table"] == "courts"
        and key["constrained_columns"] == ["court_id"]
        for key in foreign_keys
    )


def test_court_source_identity_unique_constraint_exists(db_engine):
    """Verify duplicate source identities are prevented."""

    inspector = inspect(db_engine)

    constraints = inspector.get_unique_constraints(
        "court_sources"
    )

    assert any(
        constraint["name"]
        == "uq_court_sources_source_identity"
        and set(constraint["column_names"])
        == {"source_name", "source_identifier"}
        for constraint in constraints
    )


# ---------------------------------------------------------
# Court table constraints
# ---------------------------------------------------------

def test_database_check_constraints_exist(db_engine):
    """Verify court data integrity constraints exist."""

    inspector = inspect(db_engine)

    constraints = {
        constraint["name"]
        for constraint in inspector.get_check_constraints(
            "courts"
        )
    }

    assert {
        "ck_courts_number_positive",
        "ck_courts_latitude_range",
        "ck_courts_longitude_range",
        "ck_courts_availability_status",
    } <= constraints


# ---------------------------------------------------------
# Nullable reservation policy verification
# ---------------------------------------------------------

def test_reservation_required_is_nullable(db_engine):
    """Verify unknown reservation policies are permitted."""

    inspector = inspect(db_engine)

    columns = {
        column["name"]: column
        for column in inspector.get_columns("courts")
    }

    assert "reservation_required" in columns
    assert columns["reservation_required"]["nullable"] is True


def test_reservation_required_has_no_default(db_engine):
    """Verify the previous FALSE default was removed."""

    inspector = inspect(db_engine)

    columns = {
        column["name"]: column
        for column in inspector.get_columns("courts")
    }

    assert "reservation_required" in columns
    assert columns["reservation_required"]["default"] is None


# ---------------------------------------------------------
# Phase 9 approval provenance verification
# ---------------------------------------------------------

def test_approval_provenance_columns_exist(db_engine):
    """Verify both provenance columns exist and permit NULL."""

    inspector = inspect(db_engine)

    columns = {
        column["name"]: column
        for column in inspector.get_columns(
            "court_sources"
        )
    }

    expected_columns = {
        "approval_evidence_url",
        "approval_verified_at",
    }

    assert expected_columns <= set(columns)

    for name in expected_columns:
        assert columns[name]["nullable"] is True


def test_approval_provenance_column_types(db_engine):
    """Verify provenance column types match the ORM model."""

    from sqlalchemy import DateTime, String

    inspector = inspect(db_engine)

    columns = {
        column["name"]: column
        for column in inspector.get_columns(
            "court_sources"
        )
    }

    evidence_type = columns["approval_evidence_url"]["type"]
    verified_type = columns["approval_verified_at"]["type"]

    assert isinstance(evidence_type, String)
    assert evidence_type.length == 1000

    assert isinstance(verified_type, DateTime)
    assert verified_type.timezone is True