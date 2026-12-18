"""Player registration and authentication API routes."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.dependencies.auth import (
    CurrentSession,
    require_csrf,
    require_trusted_origin,
)
from app.api.schemas.auth import (
    PlayerLogin,
    PlayerRegister,
    PlayerResponse,
)
from app.api.services.auth_config import (
    clear_session_cookie,
    get_application_origin,
    set_session_cookie,
)
from app.api.services.auth_service import (
    InvalidCredentials,
    InvalidSession,
    RegistrationConflict,
    get_authenticated_player,
    login_player,
    register_player,
    revoke_session,
)
from app.db.session import get_db


router = APIRouter(
    prefix="/auth",
    tags=["Player Authentication"],
)

DbSession = Annotated[
    Session,
    Depends(get_db),
]

MAX_AUTH_BODY_BYTES = 16384


async def read_auth_body(request: Request) -> dict:
    """Read bounded JSON without exposing credential input."""

    content_type = (
        request.headers.get("content-type", "")
        .split(";", 1)[0]
        .strip()
        .lower()
    )

    if content_type != "application/json":
        raise HTTPException(
            status_code=415,
            detail="JSON request required",
        )

    import json

    body = bytearray()

    async for chunk in request.stream():
        body.extend(chunk)

        if len(body) > MAX_AUTH_BODY_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Authentication request too large",
            )

    try:
        data = json.loads(body)

    except (ValueError, UnicodeError):
        raise HTTPException(
            status_code=422,
            detail="Invalid authentication request",
        ) from None

    if not isinstance(data, dict):
        raise HTTPException(
            status_code=422,
            detail="Invalid authentication request",
        )

    return data


async def parse_registration(
    request: Request,
) -> PlayerRegister:
    """Validate registration without echoing credentials."""

    data = await read_auth_body(request)

    try:
        return PlayerRegister.model_validate(data)

    except ValidationError:
        raise HTTPException(
            status_code=422,
            detail="Invalid registration information",
        ) from None


async def parse_login(
    request: Request,
) -> PlayerLogin:
    """Validate login without echoing credentials."""

    data = await read_auth_body(request)

    try:
        return PlayerLogin.model_validate(data)

    except ValidationError:
        raise HTTPException(
            status_code=422,
            detail="Invalid login information",
        ) from None


@router.post(
    "/register",
    response_model=PlayerResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(require_trusted_origin),
    ],
)
def register(
    request: Annotated[
        PlayerRegister,
        Depends(parse_registration),
    ],
    db: DbSession,
    response: Response,
):
    """Register a new player account."""

    response.headers["Cache-Control"] = "no-store"

    try:
        with db.begin():
            result = register_player(db, request)

        return result

    except RegistrationConflict as exc:
        raise HTTPException(
            status_code=409,
            detail="Unable to register account",
        ) from exc


@router.post(
    "/login",
    response_model=PlayerResponse,
    dependencies=[
        Depends(require_trusted_origin),
    ],
)
def login(
    request: Annotated[
        PlayerLogin,
        Depends(parse_login),
    ],
    db: DbSession,
    response: Response,
):
    """Authenticate a player and establish a session."""

    # Validate cookie configuration before database writes.
    get_application_origin()

    try:
        with db.begin():
            result = login_player(db, request)

    except InvalidCredentials as exc:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        ) from exc

    set_session_cookie(
        response,
        result.session_token,
    )

    response.headers["Cache-Control"] = "no-store"

    return result.player


@router.get(
    "/me",
    response_model=PlayerResponse,
)
def get_my_account(
    session: CurrentSession,
    db: DbSession,
    response: Response,
):
    """Retrieve the authenticated player's account."""

    response.headers["Cache-Control"] = "no-store"

    try:
        return get_authenticated_player(
            db,
            session.player_id,
        )

    except InvalidSession as exc:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        ) from exc


@router.get("/csrf")
def get_csrf_token(
    session: CurrentSession,
    response: Response,
):
    """Return the current session's CSRF token."""

    response.headers["Cache-Control"] = "no-store"

    return {
        "csrf_token": session.csrf_token,
    }


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(require_csrf),
        Depends(require_trusted_origin),
    ],
)
def logout(
    session: CurrentSession,
    db: DbSession,
):
    """Revoke the current session and clear its cookie."""

    get_application_origin()

    try:
        with db.begin():
            revoke_session(
                db,
                session_id=session.session_id,
                player_id=session.player_id,
            )

    except InvalidSession as exc:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        ) from exc

    response = Response(
        status_code=status.HTTP_204_NO_CONTENT
    )

    clear_session_cookie(response)

    response.headers["Cache-Control"] = "no-store"

    return response