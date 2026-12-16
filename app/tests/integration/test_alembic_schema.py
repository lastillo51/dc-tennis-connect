"""Read-only PostgreSQL migration verification tests."""

import os

import pytest
from sqlalchemy import DateTime, String, inspect, text


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 to enable PostgreSQL integration tests",
)


EXPECTED_REVISION = "97e9fa1b8428"


# ---------------------------------------------------------
# Database fixture
# ---------------------------------------------------------


@pytest.fixture(scope="module")
def db_engine(test_engine):
    """Use only the dedicated PostgreSQL test database."""

    assert test_engine.url.database == "dc_tennis_test"

    with test_engine.connect() as connection:
        database = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        assert database == "dc_tennis_test"

    return test_engine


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

    assert {
        "courts",
        "court_sources",
        "court_units",
        "players",
        "community_bookings",
        "player_sessions",
        "player_profiles",
        "match_requests",
    } <= tables


def test_database_revision_matches_expected(db_engine):
    """Verify PostgreSQL is at the latest migration revision."""

    with db_engine.connect() as connection:
        revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()

    assert revision == EXPECTED_REVISION


# ---------------------------------------------------------
# Existing foreign key and uniqueness constraints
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


def test_court_source_identity_unique_constraint_exists(
    db_engine,
):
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
# Existing court table constraints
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
# Approval provenance verification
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
    """Verify provenance types match the ORM model."""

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


# ---------------------------------------------------------
# Scheduling extension verification
# ---------------------------------------------------------


def test_btree_gist_extension_installed(db_engine):
    """Verify PostgreSQL supports the exclusion constraint."""

    with db_engine.connect() as connection:
        version = connection.execute(
            text("""
                SELECT extversion
                FROM pg_extension
                WHERE extname = 'btree_gist'
            """)
        ).scalar_one_or_none()

    assert version is not None


# ---------------------------------------------------------
# Player schema verification
# ---------------------------------------------------------


def test_player_columns_exist(db_engine):
    """Verify required player account columns."""

    inspector = inspect(db_engine)

    columns = {
        column["name"]: column
        for column in inspector.get_columns("players")
    }

    required_columns = {
        "id",
        "email",
        "password_hash",
        "display_name",
        "is_active",
        "created_at",
    }

    assert required_columns <= set(columns)
    assert "password" not in columns

    for name in required_columns:
        assert columns[name]["nullable"] is False


def test_player_email_unique_constraint_exists(db_engine):
    """Verify duplicate player emails are prevented."""

    inspector = inspect(db_engine)

    constraints = inspector.get_unique_constraints(
        "players"
    )

    assert any(
        constraint["name"] == "uq_players_email"
        and constraint["column_names"] == ["email"]
        for constraint in constraints
    )


def test_player_check_constraints_exist(db_engine):
    """Verify player data integrity constraints."""

    inspector = inspect(db_engine)

    constraints = {
        constraint["name"]
        for constraint in inspector.get_check_constraints(
            "players"
        )
    }

    assert {
        "ck_players_email_normalized",
        "ck_players_display_name_not_blank",
    } <= constraints


# ---------------------------------------------------------
# Court-unit schema verification
# ---------------------------------------------------------


def test_court_unit_foreign_key_exists(db_engine):
    """Verify court units reference existing facilities."""

    inspector = inspect(db_engine)

    foreign_keys = inspector.get_foreign_keys(
        "court_units"
    )

    assert any(
        key["referred_table"] == "courts"
        and key["constrained_columns"] == ["court_id"]
        and key["options"].get("ondelete") == "RESTRICT"
        for key in foreign_keys
    )


def test_court_unit_constraints_exist(db_engine):
    """Verify logical court-unit numbering constraints."""

    inspector = inspect(db_engine)

    unique_constraints = inspector.get_unique_constraints(
        "court_units"
    )

    check_constraints = {
        constraint["name"]
        for constraint in inspector.get_check_constraints(
            "court_units"
        )
    }

    assert any(
        constraint["name"]
        == "uq_court_units_facility_number"
        and set(constraint["column_names"])
        == {"court_id", "unit_number"}
        for constraint in unique_constraints
    )

    assert (
        "ck_court_units_number_positive"
        in check_constraints
    )


# ---------------------------------------------------------
# Community booking schema verification
# ---------------------------------------------------------


def test_booking_foreign_keys_exist(db_engine):
    """Verify bookings reference players and court units."""

    inspector = inspect(db_engine)

    foreign_keys = inspector.get_foreign_keys(
        "community_bookings"
    )

    assert any(
        key["referred_table"] == "players"
        and key["constrained_columns"] == ["player_id"]
        and key["options"].get("ondelete") == "RESTRICT"
        for key in foreign_keys
    )

    assert any(
        key["referred_table"] == "court_units"
        and key["constrained_columns"] == ["court_unit_id"]
        and key["options"].get("ondelete") == "RESTRICT"
        for key in foreign_keys
    )


def test_booking_timestamp_columns_are_timezone_aware(
    db_engine,
):
    """Verify timezone-aware booking timestamps."""

    inspector = inspect(db_engine)

    columns = {
        column["name"]: column
        for column in inspector.get_columns(
            "community_bookings"
        )
    }

    for name in (
        "starts_at",
        "ends_at",
        "created_at",
        "cancelled_at",
    ):
        assert isinstance(
            columns[name]["type"],
            DateTime,
        )

        assert columns[name]["type"].timezone is True

    assert columns["starts_at"]["nullable"] is False
    assert columns["ends_at"]["nullable"] is False
    assert columns["created_at"]["nullable"] is False
    assert columns["cancelled_at"]["nullable"] is True


def test_booking_check_constraints_exist(db_engine):
    """Verify booking status and time-range constraints."""

    inspector = inspect(db_engine)

    constraints = {
        constraint["name"]
        for constraint in inspector.get_check_constraints(
            "community_bookings"
        )
    }

    assert {
        "ck_bookings_valid_time_range",
        "ck_bookings_valid_status",
        "ck_bookings_cancellation_state",
    } <= constraints


def test_booking_overlap_exclusion_constraint_exists(
    db_engine,
):
    """Verify database-level booking overlap protection."""

    with db_engine.connect() as connection:
        definition = connection.execute(
            text("""
                SELECT pg_get_constraintdef(oid)
                FROM pg_constraint
                WHERE conrelid =
                    'community_bookings'::regclass
                  AND conname =
                    'ex_bookings_no_court_overlap'
                  AND contype = 'x'
            """)
        ).scalar_one_or_none()

    assert definition is not None
    assert "EXCLUDE USING gist" in definition
    assert "court_unit_id WITH =" in definition
    assert "tstzrange" in definition
    assert "starts_at" in definition
    assert "ends_at" in definition
    assert "WITH &&" in definition
    assert "[)" in definition
    assert "confirmed" in definition

# ---------------------------------------------------------
# Authentication session schema verification
# ---------------------------------------------------------

def test_player_session_columns_exist(db_engine):
    """Verify the authentication session table columns."""

    inspector = inspect(db_engine)

    columns = {
        column["name"]: column
        for column in inspector.get_columns(
            "player_sessions"
        )
    }

    assert set(columns) == {
        "id",
        "player_id",
        "token_digest",
        "csrf_token",
        "created_at",
        "expires_at",
        "revoked_at",
    }


def test_player_session_column_nullability(db_engine):
    """Verify required and optional session fields."""

    inspector = inspect(db_engine)

    columns = {
        column["name"]: column
        for column in inspector.get_columns(
            "player_sessions"
        )
    }

    for name in (
        "id",
        "player_id",
        "token_digest",
        "csrf_token",
        "created_at",
        "expires_at",
    ):
        assert columns[name]["nullable"] is False

    assert columns["revoked_at"]["nullable"] is True


def test_player_session_token_column_types(db_engine):
    """Verify session and CSRF token storage."""

    from sqlalchemy import String

    inspector = inspect(db_engine)

    columns = {
        column["name"]: column
        for column in inspector.get_columns(
            "player_sessions"
        )
    }

    digest_type = columns["token_digest"]["type"]
    csrf_type = columns["csrf_token"]["type"]

    assert isinstance(digest_type, String)
    assert isinstance(csrf_type, String)

    assert digest_type.length == 64
    assert csrf_type.length == 128


def test_player_session_timestamp_types(db_engine):
    """Verify timezone-aware session timestamps."""

    from sqlalchemy import DateTime

    inspector = inspect(db_engine)

    columns = {
        column["name"]: column
        for column in inspector.get_columns(
            "player_sessions"
        )
    }

    for name in (
        "created_at",
        "expires_at",
        "revoked_at",
    ):
        column_type = columns[name]["type"]

        assert isinstance(column_type, DateTime)
        assert column_type.timezone is True


def test_player_session_foreign_key_exists(db_engine):
    """Verify sessions reference existing players."""

    inspector = inspect(db_engine)

    foreign_keys = inspector.get_foreign_keys(
        "player_sessions"
    )

    assert any(
        key["referred_table"] == "players"
        and key["constrained_columns"] == ["player_id"]
        and key["referred_columns"] == ["id"]
        and key.get("options", {}).get("ondelete")
        == "CASCADE"
        for key in foreign_keys
    )


def test_player_session_digest_unique_constraint(db_engine):
    """Verify session token digests must be unique."""

    inspector = inspect(db_engine)

    constraints = inspector.get_unique_constraints(
        "player_sessions"
    )

    assert any(
        constraint["name"]
        == "uq_player_sessions_token_digest"
        and constraint["column_names"]
        == ["token_digest"]
        for constraint in constraints
    )


def test_player_session_check_constraints_exist(db_engine):
    """Verify session integrity constraints."""

    inspector = inspect(db_engine)

    constraints = {
        constraint["name"]
        for constraint in inspector.get_check_constraints(
            "player_sessions"
        )
    }

    assert {
        "ck_player_sessions_digest_length",
        "ck_player_sessions_expiration",
        "ck_player_sessions_revocation",
    } <= constraints


def test_player_session_indexes_exist(db_engine):
    """Verify session lookup and expiration indexes."""

    inspector = inspect(db_engine)

    indexes = {
        index["name"]
        for index in inspector.get_indexes(
            "player_sessions"
        )
    }

    assert {
        "ix_player_sessions_player_id",
        "ix_player_sessions_expires_at",
    } <= indexes