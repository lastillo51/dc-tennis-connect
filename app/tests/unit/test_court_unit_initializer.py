"""Unit tests for logical court-unit initialization."""

from unittest.mock import MagicMock, Mock

import pytest
from sqlalchemy.engine import make_url

from scripts.initialize_court_units import (
    initialize_units,
    main,
    verify_target,
)


def make_engine(
    database="dc_tennis_connect",
    host="127.0.0.1",
    port=5432,
    user="dc_tennis",
    connected_database="dc_tennis_connect",
    connected_user="dc_tennis",
    revision="08ee48828fdd",
):
    """Create a mocked PostgreSQL engine."""

    engine = MagicMock()

    engine.url = make_url(
        f"postgresql+psycopg://"
        f"{user}@{host}:{port}/{database}"
    )

    connection = (
        engine.connect.return_value.__enter__.return_value
    )

    identity_result = Mock()

    identity_result.mappings.return_value.one.return_value = {
        "database_name": connected_database,
        "database_user": connected_user,
    }

    revision_result = Mock()
    revision_result.scalar_one.return_value = revision

    connection.execute.side_effect = [
        identity_result,
        revision_result,
    ]

    return engine


def test_expected_target_accepted():
    engine = make_engine()

    verify_target(engine)

    engine.connect.assert_called_once()


@pytest.mark.parametrize(
    "overrides, expected_error",
    [
        (
            {"database": "dc_tennis_test"},
            "Unexpected database name",
        ),
        (
            {"host": "db.example.com"},
            "Nonlocal database host rejected",
        ),
        (
            {"port": 5433},
            "Unexpected database port",
        ),
        (
            {"user": "unexpected_user"},
            "Unexpected database user",
        ),
    ],
)
def test_invalid_target_rejected(
    overrides,
    expected_error,
):
    engine = make_engine(**overrides)

    with pytest.raises(
        ValueError,
        match=expected_error,
    ):
        verify_target(engine)

    engine.connect.assert_not_called()


def test_connected_database_mismatch_rejected():
    engine = make_engine(
        connected_database="dc_tennis_test"
    )

    with pytest.raises(
        ValueError,
        match="Connected database mismatch",
    ):
        verify_target(engine)


def test_connected_user_mismatch_rejected():
    engine = make_engine(
        connected_user="unexpected_user"
    )

    with pytest.raises(
        ValueError,
        match="Connected database user mismatch",
    ):
        verify_target(engine)


def test_outdated_revision_rejected():
    engine = make_engine(
        revision="20f108aa0b87"
    )

    with pytest.raises(
        ValueError,
        match="Unexpected database revision",
    ):
        verify_target(engine)


def test_cli_rejects_unauthorized_database(monkeypatch):
    monkeypatch.setattr(
        "scripts.initialize_court_units.get_engine",
        lambda: pytest.fail(
            "Unauthorized database accessed"
        ),
    )

    assert main([
        "--database",
        "dc_tennis_test",
    ]) == 1


def test_cli_apply_requires_environment_authorization(
    monkeypatch,
):
    monkeypatch.delenv(
        "ALLOW_COURT_UNIT_INIT",
        raising=False,
    )

    monkeypatch.setattr(
        "scripts.initialize_court_units.get_engine",
        lambda: pytest.fail(
            "Database accessed without authorization"
        ),
    )

    assert main(["--apply"]) == 1


def test_cli_defaults_to_dry_run(
    monkeypatch,
    capsys,
):
    engine = make_engine()
    session = MagicMock()

    session_context = MagicMock()
    session_context.__enter__.return_value = session

    initializer = Mock(
        return_value={
            "facilities": 1,
            "expected_units": 2,
            "missing_units": 2,
            "existing_units": 0,
            "inserted": 0,
            "disabled_new_units": 0,
        }
    )

    monkeypatch.setattr(
        "scripts.initialize_court_units.get_engine",
        lambda: engine,
    )

    monkeypatch.setattr(
        "scripts.initialize_court_units.Session",
        lambda engine: session_context,
    )

    monkeypatch.setattr(
        "scripts.initialize_court_units.initialize_units",
        initializer,
    )

    assert main([]) == 0

    initializer.assert_called_once_with(
        session,
        apply=False,
    )

    assert (
        "DRY RUN: No database changes"
        in capsys.readouterr().out
    )


def test_initializer_requires_active_transaction():
    session = Mock()

    session.in_transaction.return_value = False

    with pytest.raises(
        ValueError,
        match="An active database transaction is required",
    ):
        initialize_units(session)

    session.scalars.assert_not_called()
    session.add.assert_not_called()
    session.flush.assert_not_called()