"""Authentication and CSRF dependencies."""

from collections.abc import Generator
from typing import Annotated

from fastapi import (
    Depends,
    Header,
    HTTPException,
    Request,
    status,
)
from sqlalchemy.orm import Session

from app.api.services.auth_config import (
    get_application_origin,
)
from app.api.services.auth_service import (
    AuthenticatedSession,
    InvalidSession,
    validate_session,
)
from app.api.services.session_tokens import (
    SESSION_COOKIE_NAME,
    verify_csrf_token,
)
from app.db.session import get_session_factory


def get_auth_db() -> Generator[Session, None, None]:
    """Provide an independent authentication session."""

    with get_session_factory()() as db:
        yield db


AuthDbSession = Annotated[
    Session,
    Depends(get_auth_db),
]


def get_current_session(
    request: Request,
    db: AuthDbSession,
) -> AuthenticatedSession:
    """Resolve the current authenticated session."""

    token = request.cookies.get(
        SESSION_COOKIE_NAME
    )

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    try:
        return validate_session(db, token)

    except InvalidSession as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        ) from exc

    finally:
        # Release the authentication read transaction.
        if db.in_transaction():
            db.rollback()


CurrentSession = Annotated[
    AuthenticatedSession,
    Depends(get_current_session),
]


def get_current_player_id(
    session: CurrentSession,
) -> int:
    """Return the trusted authenticated player identity."""

    return session.player_id


def require_trusted_origin(
    request: Request,
) -> None:
    """Reject requests from untrusted browser origins."""

    origin = request.headers.get("origin")

    if origin != get_application_origin():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Untrusted request origin",
        )


def require_csrf(
    session: CurrentSession,
    csrf_token: Annotated[
        str | None,
        Header(alias="X-CSRF-Token"),
    ] = None,
) -> None:
    """Require a valid session-associated CSRF token."""

    if not verify_csrf_token(
        csrf_token or "",
        session.csrf_token,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed",
        )