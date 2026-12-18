"""Protected community booking API routes."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    status,
    Response,
)
from sqlalchemy.orm import Session

from app.api.dependencies.auth import (
    get_current_player_id,
    require_csrf,
    require_trusted_origin,
)

from app.api.schemas.scheduling import (
    BookingCreate,
    BookingResponse,
)
from app.api.services.scheduling_policy import (
    SchedulingPolicyError,
)
from app.api.services.scheduling_service import (
    SchedulingConflict,
    SchedulingForbidden,
    SchedulingNotFound,
    cancel_booking,
    create_booking,
    list_player_bookings,
)
from app.db.session import get_db


router = APIRouter(
    prefix="/bookings",
    tags=["Community Bookings"],
)

DbSession = Annotated[
    Session,
    Depends(get_db),
]

CurrentPlayerId = Annotated[
    int,
    Depends(get_current_player_id),
]

BookingId = Annotated[
    int,
    Path(gt=0),
]

@router.post(
    "/",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(require_csrf),
        Depends(require_trusted_origin),
    ],
)
def create_community_booking(
    request: BookingCreate,
    player_id: CurrentPlayerId,
    db: DbSession,
):
    """Create a booking for the authenticated player."""

    try:
        with db.begin():
            result = create_booking(
                db,
                player_id=player_id,
                court_unit_id=request.court_unit_id,
                starts_at=request.starts_at,
            )

        return result

    except SchedulingPolicyError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except SchedulingNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except SchedulingForbidden as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

    except SchedulingConflict as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc


@router.get(
    "/me",
    response_model=list[BookingResponse],
)
def get_my_bookings(
    player_id: CurrentPlayerId,
    db: DbSession,
    response: Response,
):
    """Retrieve the authenticated player's bookings."""

    response.headers["Cache-Control"] = "no-store"

    try:
        return list_player_bookings(
            db,
            player_id=player_id,
        )

    except SchedulingForbidden as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

@router.delete(
    "/{booking_id}",
    response_model=BookingResponse,
    dependencies=[
        Depends(require_csrf),
        Depends(require_trusted_origin),
    ],
)
def cancel_community_booking(
    booking_id: BookingId,
    player_id: CurrentPlayerId,
    db: DbSession,
):
    """Cancel a booking owned by the authenticated player."""

    try:
        with db.begin():
            result = cancel_booking(
                db,
                player_id=player_id,
                booking_id=booking_id,
            )

        return result

    except SchedulingNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except SchedulingForbidden as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

    except SchedulingConflict as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc