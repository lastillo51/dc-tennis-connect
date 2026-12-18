"""Authenticated player profile and discovery endpoints."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Query,
    Response,
)
from sqlalchemy.orm import Session

from app.api.dependencies.auth import (
    get_current_player_id,
    require_csrf,
    require_trusted_origin,
)
from app.api.schemas.player_profile import (
    PlayerDiscoveryResponse,
    PlayerProfileResponse,
    PlayerProfileUpdate,
    PlayingPreference,
    PublicPlayerProfile,
    SkillLevel,
)
from app.api.services.player_service import (
    PlayerNotFound,
    discover_players,
    get_discoverable_profile,
    get_my_profile,
    upsert_profile,
)
from app.db.session import get_db


router = APIRouter(
    prefix="/players",
    tags=["Players"],
)

DbSession = Annotated[
    Session,
    Depends(get_db),
]

CurrentPlayerId = Annotated[
    int,
    Depends(get_current_player_id),
]


def prevent_caching(response: Response) -> None:
    """Prevent caching of authenticated player information."""

    response.headers["Cache-Control"] = "no-store"


def profile_not_found() -> HTTPException:
    """Return a generic response without exposing visibility."""

    return HTTPException(
        status_code=404,
        detail="Profile not found",
        headers={"Cache-Control": "no-store"},
    )


@router.get(
    "/me/profile",
    response_model=PlayerProfileResponse,
)
def read_my_profile(
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
):
    """Retrieve the authenticated player's tennis profile."""

    prevent_caching(response)

    try:
        with db.begin():
            return get_my_profile(
                db,
                player_id=player_id,
            )

    except PlayerNotFound as exc:
        raise profile_not_found() from exc


@router.put(
    "/me/profile",
    response_model=PlayerProfileResponse,
    dependencies=[
        Depends(require_trusted_origin),
        Depends(require_csrf),
    ],
)
def update_my_profile(
    data: PlayerProfileUpdate,
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
):
    """Create or replace the authenticated player's profile."""

    prevent_caching(response)

    try:
        with db.begin():
            return upsert_profile(
                db,
                player_id=player_id,
                data=data,
            )

    except PlayerNotFound as exc:
        raise profile_not_found() from exc


@router.get(
    "/discover",
    response_model=PlayerDiscoveryResponse,
)
def search_players(
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
    skill_level: SkillLevel | None = None,
    playing_preference: PlayingPreference | None = None,
    limit: int = Query(
        default=20,
        ge=1,
        le=50,
    ),
    offset: int = Query(
        default=0,
        ge=0,
        le=10000,
    ),
):
    """Discover active players who opted into visibility."""

    prevent_caching(response)

    try:
        with db.begin():
            return discover_players(
                db,
                viewer_id=player_id,
                skill_level=skill_level,
                playing_preference=playing_preference,
                limit=limit,
                offset=offset,
            )

    except PlayerNotFound as exc:
        raise profile_not_found() from exc


@router.get(
    "/{target_player_id}/profile",
    response_model=PublicPlayerProfile,
)
def read_player_profile(
    target_player_id: Annotated[int, Path(gt=0)],
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
):
    """Retrieve another player's discoverable profile."""

    prevent_caching(response)

    try:
        with db.begin():
            return get_discoverable_profile(
                db,
                viewer_id=player_id,
                player_id=target_player_id,
            )

    except PlayerNotFound as exc:
        raise profile_not_found() from exc