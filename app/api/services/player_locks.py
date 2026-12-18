"""Shared player row locking for scheduling and matching."""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Player


class PlayerLockError(Exception):
    """A required player could not be locked."""


def lock_players(
    db: Session,
    player_ids: Iterable[int],
    *,
    require_active: bool = True,
) -> dict[int, Player]:
    """Lock player rows in ascending identifier order."""

    if not db.in_transaction():
        raise RuntimeError(
            "An active database transaction is required"
        )

    identifiers = sorted(set(player_ids))

    if not identifiers:
        raise ValueError(
            "At least one player identifier is required"
        )

    locked = {}

    for player_id in identifiers:
        player = db.scalar(
            select(Player)
            .where(Player.id == player_id)
            .with_for_update()
            .execution_options(
                populate_existing=True
            )
        )

        if player is None:
            raise PlayerLockError(
                "Required player not found"
            )

        if require_active and not player.is_active:
            raise PlayerLockError(
                "Active player account required"
            )

        locked[player_id] = player

    return locked