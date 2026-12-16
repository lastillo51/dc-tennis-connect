"""Server-rendered frontend routes."""

from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
)
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.api.services.court_service import (
    get_court_by_id,
    search_courts,
)
from app.api.services.maps_service import build_google_maps_url
from app.db.session import get_db


BASE_DIR = Path(__file__).resolve().parents[1]

templates = Jinja2Templates(
    directory=str(BASE_DIR / "templates")
)

router = APIRouter(
    prefix="/web",
    tags=["web"],
)

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_class=HTMLResponse)
def homepage(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "page_title": "DC Tennis Connect",
        },
    )


@router.get("/courts", response_class=HTMLResponse)
def court_directory(
    request: Request,
    db: DbSession,
    q: str = Query(default="", max_length=100),
    public_only: bool = False,
):
    courts = search_courts(
        db,
        query=q,
        public_only=public_only,
    )

    return templates.TemplateResponse(
        request=request,
        name="courts/index.html",
        context={
            "page_title": "Explore Courts",
            "courts": courts,
            "search_query": q,
            "public_only": public_only,
            "result_count": len(courts),
        },
    )


@router.get(
    "/courts/{court_id}",
    response_class=HTMLResponse,
)
def court_detail(
    request: Request,
    court_id: int,
    db: DbSession,
):
    court = get_court_by_id(
        db,
        court_id,
    )

    if court is None:
        raise HTTPException(
            status_code=404,
            detail="Court not found",
        )

    google_maps_url = build_google_maps_url(
        court.location
    )

    return templates.TemplateResponse(
        request=request,
        name="courts/detail.html",
        context={
            "page_title": court.name,
            "court": court,
            "google_maps_url": google_maps_url,
        },
    )


@router.get(
    "/register",
    response_class=HTMLResponse,
)
def registration_page(request: Request):
    """Render the player registration page."""

    response = templates.TemplateResponse(
        request=request,
        name="auth/register.html",
        context={
            "page_title": "Create Account",
        },
    )

    response.headers["Cache-Control"] = "no-store"

    return response


@router.get(
    "/login",
    response_class=HTMLResponse,
)
def login_page(request: Request):
    """Render the player login page."""

    response = templates.TemplateResponse(
        request=request,
        name="auth/login.html",
        context={
            "page_title": "Log In",
        },
    )

    response.headers["Cache-Control"] = "no-store"

    return response


@router.get(
    "/account",
    response_class=HTMLResponse,
)
def account_page(request: Request):
    """Render the account page shell."""

    response = templates.TemplateResponse(
        request=request,
        name="auth/account.html",
        context={
            "page_title": "My Account",
        },
    )

    response.headers["Cache-Control"] = "no-store"

    return response

@router.get(
    "/courts/{court_id}/schedule",
    response_class=HTMLResponse,
)
def court_schedule_page(
    request: Request,
    court_id: int,
    db: DbSession,
):
    """Render the community scheduling page."""

    court = get_court_by_id(
        db,
        court_id,
    )

    if court is None:
        raise HTTPException(
            status_code=404,
            detail="Court not found",
        )

    response = templates.TemplateResponse(
        request=request,
        name="courts/schedule.html",
        context={
            "page_title": f"Schedule - {court.name}",
            "court": court,
        },
    )

    response.headers["Cache-Control"] = "no-store"

    return response

@router.get(
    "/bookings",
    response_class=HTMLResponse,
)
def personal_bookings_page(request: Request):
    """Render the personal booking dashboard shell."""

    response = templates.TemplateResponse(
        request=request,
        name="auth/bookings.html",
        context={
            "page_title": "My Bookings",
        },
    )

    response.headers["Cache-Control"] = "no-store"

    return response


@router.get(
    "/profile",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def player_profile_page(request: Request):
    """Render the authenticated player profile interface."""

    return templates.TemplateResponse(
        request=request,
        name="players/profile.html",
        context={
            "page_title": "My Tennis Profile",
        },
        headers={
            "Cache-Control": "no-store",
        },
    )


@router.get(
    "/players",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def player_discovery_page(request: Request):
    """Render the player discovery interface."""

    return templates.TemplateResponse(
        request=request,
        name="players/discover.html",
        context={
            "page_title": "Find Players",
        },
        headers={
            "Cache-Control": "no-store",
        },
    )


@router.get(
    "/matches/invite",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def match_invitation_page(request: Request):
    """Render the match invitation interface."""

    return templates.TemplateResponse(
        request=request,
        name="matches/invite.html",
        context={
            "page_title": "Send Match Invitation",
        },
        headers={
            "Cache-Control": "no-store",
        },
    )


@router.get(
    "/matches",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def match_dashboard_page(request: Request):
    """Render the personal match dashboard."""

    return templates.TemplateResponse(
        request=request,
        name="matches/dashboard.html",
        context={
            "page_title": "My Matches",
        },
        headers={
            "Cache-Control": "no-store",
        },
    )