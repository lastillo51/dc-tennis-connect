"""Public community scheduling API routes."""

from datetime import date
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    Query,
)
from sqlalchemy.orm import Session

from app.api.schemas.scheduling import (
    CourtUnitResponse,
    FacilityScheduleResponse,
)
from app.api.services.scheduling_service import (
    SchedulingNotFound,
    get_facility_schedule,
    list_court_units,
)
from app.db.session import get_db


router = APIRouter(
    prefix="/courts",
    tags=["Community Scheduling"],
)

DbSession = Annotated[
    Session,
    Depends(get_db),
]

CourtId = Annotated[
    int,
    Path(gt=0),
]


@router.get(
    "/{court_id}/units",
    response_model=list[CourtUnitResponse],
)
def get_court_units(
    court_id: CourtId,
    db: DbSession,
):
    """Retrieve logical court units."""

    try:
        return list_court_units(db, court_id)

    except SchedulingNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc


@router.get(
    "/{court_id}/schedule",
    response_model=FacilityScheduleResponse,
)
def get_court_schedule(
    court_id: CourtId,
    db: DbSession,
    schedule_date: Annotated[
        date,
        Query(alias="date"),
    ],
):
    """Retrieve a facility's daily community schedule."""

    try:
        return get_facility_schedule(
            db,
            court_id,
            schedule_date,
        )

    except SchedulingNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc