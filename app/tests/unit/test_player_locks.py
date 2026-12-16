"""Unit tests for shared player locking."""

from unittest.mock import Mock

import pytest

from app.api.services.player_locks import (
    PlayerLockError,
    lock_players,
)


def make_db():
    db = Mock()
    db.in_transaction.return_value = True

    return db


def make_player(player_id, *, active=True):
    player = Mock()
    player.id = player_id
    player.is_active = active

    return player


def test_lock_players_requires_transaction():
    db = make_db()
    db.in_transaction.return_value = False

    with pytest.raises(
        RuntimeError,
        match="active database transaction",
    ):
        lock_players(db, [1])

    db.scalar.assert_not_called()


def test_empty_player_list_rejected():
    db = make_db()

    with pytest.raises(ValueError):
        lock_players(db, [])

    db.scalar.assert_not_called()


def test_players_locked_in_ascending_order():
    db = make_db()

    db.scalar.side_effect = [
        make_player(10),
        make_player(20),
        make_player(30),
    ]

    result = lock_players(
        db,
        [30, 10, 20],
    )

    assert list(result) == [10, 20, 30]

    actual_order = []

    for call in db.scalar.call_args_list:
        statement = call.args[0]

        parameters = statement.compile().params

        actual_order.append(
            next(iter(parameters.values()))
        )

    assert actual_order == [10, 20, 30]


def test_duplicate_player_ids_locked_once():
    db = make_db()

    db.scalar.return_value = make_player(10)

    result = lock_players(
        db,
        [10, 10, 10],
    )

    assert list(result) == [10]
    assert db.scalar.call_count == 1


def test_missing_player_rejected():
    db = make_db()
    db.scalar.return_value = None

    with pytest.raises(PlayerLockError):
        lock_players(db, [10])


def test_inactive_player_rejected():
    db = make_db()

    db.scalar.return_value = make_player(
        10,
        active=False,
    )

    with pytest.raises(
        PlayerLockError,
        match="Active player account",
    ):
        lock_players(db, [10])


def test_inactive_player_can_be_locked_for_cleanup():
    db = make_db()

    db.scalar.return_value = make_player(
        10,
        active=False,
    )

    result = lock_players(
        db,
        [10],
        require_active=False,
    )

    assert result[10].is_active is False


def test_player_query_uses_for_update():
    db = make_db()
    db.scalar.return_value = make_player(10)

    lock_players(db, [10])

    statement = db.scalar.call_args.args[0]

    assert "FOR UPDATE" in str(statement)