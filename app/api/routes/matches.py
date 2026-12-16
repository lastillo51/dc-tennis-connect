"""Authenticated match invitation and coordination routes."""

from typing import Annotated, Literal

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
from app.api.schemas.match import (
    MatchBookingUpdate,
    MatchListResponse,
    MatchRequestCreate,
    MatchResponse,
)
from app.api.services.match_service import (
    MatchConflict,
    MatchForbidden,
    MatchNotFound,
    accept_match,
    associate_booking,
    cancel_match,
    create_match,
    decline_match,
    get_match,
    list_matches,
)
from app.db.session import get_db


router = APIRouter(
    prefix="/matches",
    tags=["Match Coordination"],
)

DbSession = Annotated[
    Session,
    Depends(get_db),
]

CurrentPlayerId = Annotated[
    int,
    Depends(get_current_player_id),
]

MatchId = Annotated[
    int,
    Path(gt=0, le=2147483647),
]

WRITE_DEPENDENCIES = [
    Depends(require_csrf),
    Depends(require_trusted_origin),
]


def execute_operation(
    db,
    response,
    operation,
    **kwargs,
):
    """Execute one match operation transactionally."""

    response.headers["Cache-Control"] = "no-store"

    try:
        with db.begin():
            result = operation(db, **kwargs)

        return result

    except MatchNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
            headers={"Cache-Control": "no-store"},
        ) from exc

    except MatchForbidden as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
            headers={"Cache-Control": "no-store"},
        ) from exc

    except MatchConflict as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
            headers={"Cache-Control": "no-store"},
        ) from exc


@router.post(
    "/",
    response_model=MatchResponse,
    status_code=201,
    dependencies=WRITE_DEPENDENCIES,
)
def create_invitation(
    data: MatchRequestCreate,
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
):
    return execute_operation(
        db,
        response,
        create_match,
        player_id=player_id,
        data=data,
    )


@router.get(
    "/me",
    response_model=MatchListResponse,
)
def read_my_matches(
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
    direction: Literal[
        "all", "incoming", "outgoing"
    ] = "all",
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=10000),
):
    return execute_operation(
        db,
        response,
        list_matches,
        player_id=player_id,
        direction=direction,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{match_id}",
    response_model=MatchResponse,
)
def read_match(
    match_id: MatchId,
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
):
    return execute_operation(
        db,
        response,
        get_match,
        player_id=player_id,
        match_id=match_id,
    )


@router.post(
    "/{match_id}/accept",
    response_model=MatchResponse,
    dependencies=WRITE_DEPENDENCIES,
)
def accept_invitation(
    match_id: MatchId,
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
):
    return execute_operation(
        db,
        response,
        accept_match,
        player_id=player_id,
        match_id=match_id,
    )


@router.post(
    "/{match_id}/decline",
    response_model=MatchResponse,
    dependencies=WRITE_DEPENDENCIES,
)
def decline_invitation(
    match_id: MatchId,
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
):
    return execute_operation(
        db,
        response,
        decline_match,
        player_id=player_id,
        match_id=match_id,
    )


@router.post(
    "/{match_id}/cancel",
    response_model=MatchResponse,
    dependencies=WRITE_DEPENDENCIES,
)
def cancel_invitation(
    match_id: MatchId,
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
):
    return execute_operation(
        db,
        response,
        cancel_match,
        player_id=player_id,
        match_id=match_id,
    )


@router.put(
    "/{match_id}/booking",
    response_model=MatchResponse,
    dependencies=WRITE_DEPENDENCIES,
)
def update_match_booking(
    match_id: MatchId,
    data: MatchBookingUpdate,
    db: DbSession,
    player_id: CurrentPlayerId,
    response: Response,
):
    return execute_operation(
        db,
        response,
        associate_booking,
        player_id=player_id,
        match_id=match_id,
        booking_id=data.booking_id,
    )