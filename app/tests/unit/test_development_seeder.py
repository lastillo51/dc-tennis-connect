"""Unit tests for development-only DPR court seeding."""

from unittest.mock import MagicMock, Mock

import pytest
from sqlalchemy.engine import make_url

from scripts.seed_development_courts import (
    main,
    prepare_candidates,
    verify_target,
)


# ---------------------------------------------------------
# Dry-run and authorization tests
# ---------------------------------------------------------


def test_dry_run_does_not_require_database(
    tmp_path,
    monkeypatch,
    capsys,
):
    """Dry-run must not initialize a database engine."""

    source = tmp_path / "source.json"

    monkeypatch.setattr(
        "scripts.seed_development_courts.prepare_candidates",
        lambda path: ([Mock(active=True)], 1),
    )

    monkeypatch.setattr(
        "scripts.seed_development_courts.get_engine",
        lambda: pytest.fail(
            "Database accessed during dry-run"
        ),
    )

    result = main(["--source", str(source)])

    assert result == 0

    output = capsys.readouterr().out

    assert "Eligible active properties: 1" in output
    assert "Excluded properties: 1" in output
    assert "DRY RUN: No database changes" in output


def test_wrong_database_rejected(monkeypatch):
    """The development seeder must reject the test database."""

    monkeypatch.setattr(
        "scripts.seed_development_courts.get_engine",
        lambda: pytest.fail(
            "Unauthorized database accessed"
        ),
    )

    assert main([
        "--database",
        "dc_tennis_test",
    ]) == 1


def test_apply_requires_explicit_environment_flag(
    monkeypatch,
):
    """Database writes require ALLOW_DEV_SEED=1."""

    monkeypatch.delenv(
        "ALLOW_DEV_SEED",
        raising=False,
    )

    monkeypatch.setattr(
        "scripts.seed_development_courts.prepare_candidates",
        lambda path: ([], 0),
    )

    monkeypatch.setattr(
        "scripts.seed_development_courts.get_engine",
        lambda: pytest.fail(
            "Database accessed without authorization"
        ),
    )

    assert main(["--apply"]) == 1


# ---------------------------------------------------------
# Database configuration safety tests
# ---------------------------------------------------------


@pytest.mark.parametrize(
    "host",
    [
        "db.example.com",
        "192.0.2.10",
    ],
)
def test_remote_database_host_rejected(host):
    """Only the configured local PostgreSQL host is permitted."""

    engine = Mock()

    engine.url = make_url(
        f"postgresql+psycopg://"
        f"dc_tennis@{host}:5432/dc_tennis_connect"
    )

    with pytest.raises(
        ValueError,
        match="Nonlocal database host rejected",
    ):
        verify_target(engine)

    engine.connect.assert_not_called()


def test_unexpected_database_port_rejected():
    """Reject PostgreSQL connections using an unexpected port."""

    engine = Mock()

    engine.url = make_url(
        "postgresql+psycopg://"
        "dc_tennis@127.0.0.1:5433/dc_tennis_connect"
    )

    with pytest.raises(
        ValueError,
        match="Unexpected database port",
    ):
        verify_target(engine)

    engine.connect.assert_not_called()


def test_unexpected_database_user_rejected():
    """Reject connections using an unexpected database role."""

    engine = Mock()

    engine.url = make_url(
        "postgresql+psycopg://"
        "unexpected_user@127.0.0.1:5432/dc_tennis_connect"
    )

    with pytest.raises(
        ValueError,
        match="Unexpected database user",
    ):
        verify_target(engine)

    engine.connect.assert_not_called()


def test_unexpected_database_name_rejected():
    """Reject an incorrectly configured database connection."""

    engine = Mock()

    engine.url = make_url(
        "postgresql+psycopg://"
        "dc_tennis@127.0.0.1:5432/dc_tennis_test"
    )

    with pytest.raises(
        ValueError,
        match="Unexpected database name",
    ):
        verify_target(engine)

    engine.connect.assert_not_called()


# ---------------------------------------------------------
# Connected PostgreSQL identity tests
# ---------------------------------------------------------


def make_mock_engine(
    database_name="dc_tennis_connect",
    database_user="dc_tennis",
):
    """Create a mocked engine with a configurable server identity."""

    engine = MagicMock()

    engine.url = make_url(
        "postgresql+psycopg://"
        "dc_tennis@127.0.0.1:5432/dc_tennis_connect"
    )

    connection = (
        engine.connect.return_value.__enter__.return_value
    )

    connection.execute.return_value.mappings.return_value.one.return_value = {
        "database_name": database_name,
        "database_user": database_user,
    }

    return engine


def test_expected_database_identity_accepted():
    """Accept the expected development database identity."""

    engine = make_mock_engine()

    verify_target(engine)

    engine.connect.assert_called_once()


def test_connected_database_mismatch_rejected():
    """Reject a server reporting an unexpected database name."""

    engine = make_mock_engine(
        database_name="dc_tennis_test",
    )

    with pytest.raises(
        ValueError,
        match="Connected database mismatch",
    ):
        verify_target(engine)


def test_connected_database_user_mismatch_rejected():
    """Reject a server reporting an unexpected database user."""

    engine = make_mock_engine(
        database_user="unexpected_user",
    )

    with pytest.raises(
        ValueError,
        match="Connected database user mismatch",
    ):
        verify_target(engine)


# ---------------------------------------------------------
# Source candidate validation tests
# ---------------------------------------------------------


def test_only_active_candidates_are_selected(
    tmp_path,
    monkeypatch,
):
    """Exclude inactive and unknown-active properties."""

    active = Mock(
        source_identifier="DPR_900001",
        active=True,
    )

    inactive = Mock(
        source_identifier="DPR_900002",
        active=False,
    )

    unknown = Mock(
        source_identifier="DPR_900003",
        active=None,
    )

    monkeypatch.setattr(
        "scripts.seed_development_courts.load_dpr_candidates",
        lambda path: {
            "valid": [active, inactive, unknown],
            "rejected": [],
            "total": 3,
        },
    )

    candidates, excluded = prepare_candidates(
        tmp_path / "source.json"
    )

    assert candidates == [active]
    assert excluded == 2


def test_rejected_source_records_abort_preparation(
    tmp_path,
    monkeypatch,
):
    """A malformed source batch must not proceed."""

    monkeypatch.setattr(
        "scripts.seed_development_courts.load_dpr_candidates",
        lambda path: {
            "valid": [],
            "rejected": [
                {
                    "index": 0,
                    "reason": "ValidationError",
                }
            ],
            "total": 1,
        },
    )

    with pytest.raises(
        ValueError,
        match="Source contains rejected records",
    ):
        prepare_candidates(
            tmp_path / "source.json"
        )


def test_duplicate_source_identifiers_rejected(
    tmp_path,
    monkeypatch,
):
    """Duplicate source identities must abort preparation."""

    first = Mock(
        source_identifier="DPR_900001",
        active=True,
    )

    second = Mock(
        source_identifier="DPR_900001",
        active=True,
    )

    monkeypatch.setattr(
        "scripts.seed_development_courts.load_dpr_candidates",
        lambda path: {
            "valid": [first, second],
            "rejected": [],
            "total": 2,
        },
    )

    with pytest.raises(
        ValueError,
        match="Duplicate source identities",
    ):
        prepare_candidates(
            tmp_path / "source.json"
        )