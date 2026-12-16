"""Player profile and discovery business logic."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas.player_profile import (
    PlayerDiscoveryResponse,
    PlayerProfileResponse,
    PlayerProfileUpdate,
    PlayingPreference,
    PublicPlayerProfile,
    SkillLevel,
)
from app.db.models import Player, PlayerProfile


DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 50
MAX_OFFSET = 10000


class PlayerNotFound(Exception):
    """The requested player or profile is unavailable."""


def require_transaction(db: Session) -> None:
    """Require the caller to manage the transaction."""

    if not db.in_transaction():
        raise RuntimeError(
            "Player service requires an active transaction"
        )


def get_active_player(
    db: Session,
    player_id: int,
    *,
    lock: bool = False,
) -> Player:
    """Retrieve an active player account."""

    statement = select(Player).where(
        Player.id == player_id,
        Player.is_active.is_(True),
    )

    if lock:
        statement = (
            statement
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    player = db.scalar(statement)

    if player is None:
        raise PlayerNotFound("Player not found")

    return player


def to_public_profile(
    player: Player,
    profile: PlayerProfile,
) -> PublicPlayerProfile:
    """Explicitly allowlist publicly visible profile fields."""

    return PublicPlayerProfile(
        player_id=player.id,
        display_name=player.display_name,
        skill_level=profile.skill_level,
        playing_preference=profile.playing_preference,
        availability_description=(
            profile.availability_description
        ),
        bio=profile.bio,
    )


def to_owner_profile(
    player: Player,
    profile: PlayerProfile,
) -> PlayerProfileResponse:
    """Construct the profile owner's response."""

    public = to_public_profile(
        player,
        profile,
    )

    return PlayerProfileResponse(
        **public.model_dump(),
        discoverable=profile.discoverable,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def get_my_profile(
    db: Session,
    *,
    player_id: int,
) -> PlayerProfileResponse:
    """Retrieve the authenticated player's own profile."""

    player = get_active_player(
        db,
        player_id,
    )

    profile = db.get(
        PlayerProfile,
        player.id,
    )

    if profile is None:
        raise PlayerNotFound("Profile not found")

    return to_owner_profile(
        player,
        profile,
    )


def upsert_profile(
    db: Session,
    *,
    player_id: int,
    data: PlayerProfileUpdate,
) -> PlayerProfileResponse:
    """Create or replace a player's tennis profile."""

    require_transaction(db)

    # Serialize profile writes for this player.
    player = get_active_player(
        db,
        player_id,
        lock=True,
    )

    profile = db.scalar(
        select(PlayerProfile)
        .where(
            PlayerProfile.player_id == player.id
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if profile is None:
        profile = PlayerProfile(
            player_id=player.id,
            skill_level=data.skill_level.value,
            playing_preference=(
                data.playing_preference.value
            ),
        )

        db.add(profile)

    profile.skill_level = data.skill_level.value

    profile.playing_preference = (
        data.playing_preference.value
    )

    profile.availability_description = (
        data.availability_description
    )

    profile.bio = data.bio

    profile.discoverable = data.discoverable

    db.flush()
    db.refresh(profile)

    return to_owner_profile(
        player,
        profile,
    )


def get_discoverable_profile(
    db: Session,
    *,
    viewer_id: int,
    player_id: int,
) -> PublicPlayerProfile:
    """Retrieve another player's discoverable profile."""

    get_active_player(
        db,
        viewer_id,
    )

    statement = (
        select(Player, PlayerProfile)
        .join(
            PlayerProfile,
            PlayerProfile.player_id == Player.id,
        )
        .where(
            Player.id == player_id,
            Player.id != viewer_id,
            Player.is_active.is_(True),
            PlayerProfile.discoverable.is_(True),
        )
    )

    result = db.execute(
        statement
    ).one_or_none()

    if result is None:
        raise PlayerNotFound("Profile not found")

    player, profile = result

    return to_public_profile(
        player,
        profile,
    )


def discover_players(
    db: Session,
    *,
    viewer_id: int,
    skill_level: SkillLevel | None = None,
    playing_preference: PlayingPreference | None = None,
    limit: int = DEFAULT_PAGE_SIZE,
    offset: int = 0,
) -> PlayerDiscoveryResponse:
    """Retrieve a bounded page of discoverable players."""

    if not 1 <= limit <= MAX_PAGE_SIZE:
        raise ValueError("Invalid page size")

    if not 0 <= offset <= MAX_OFFSET:
        raise ValueError("Invalid page offset")

    get_active_player(
        db,
        viewer_id,
    )

    conditions = [
        Player.id != viewer_id,
        Player.is_active.is_(True),
        PlayerProfile.discoverable.is_(True),
    ]

    if skill_level is not None:
        conditions.append(
            PlayerProfile.skill_level
            == skill_level.value
        )

    if playing_preference is not None:
        conditions.append(
            PlayerProfile.playing_preference
            == playing_preference.value
        )

    statement = (
        select(Player, PlayerProfile)
        .join(
            PlayerProfile,
            PlayerProfile.player_id == Player.id,
        )
        .where(*conditions)
    )

    total = db.scalar(
        select(func.count())
        .select_from(Player)
        .join(
            PlayerProfile,
            PlayerProfile.player_id == Player.id,
        )
        .where(*conditions)
    )

    rows = db.execute(
        statement
        .order_by(
            func.lower(Player.display_name),
            Player.id,
        )
        .offset(offset)
        .limit(limit)
    ).all()

    items = [
        to_public_profile(player, profile)
        for player, profile in rows
    ]

    total = int(total or 0)

    return PlayerDiscoveryResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(items) < total,
    )