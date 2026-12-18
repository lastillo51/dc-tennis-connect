"""Security configuration for player authentication."""

import os
from urllib.parse import urlsplit

from fastapi import Response

from app.api.services.session_tokens import (
    SESSION_COOKIE_NAME,
    SESSION_LIFETIME,
)


def allow_local_http() -> bool:
    """Allow insecure cookie transport only for local development."""

    return os.getenv("AUTH_ALLOW_LOCAL_HTTP") == "1"


def get_application_origin() -> str:
    """Return the explicitly configured trusted browser origin."""

    origin = os.getenv(
        "AUTH_APPLICATION_ORIGIN",
        "http://127.0.0.1:8000",
    )

    parsed = urlsplit(origin)

    if (
        not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError(
            "Invalid authentication application origin"
        )

    if parsed.scheme == "https":
        return origin

    if (
        parsed.scheme == "http"
        and allow_local_http()
        and parsed.hostname in {
            "127.0.0.1",
            "localhost",
        }
    ):
        return origin

    raise RuntimeError(
        "HTTPS required outside local development"
    )


def session_cookie_secure() -> bool:
    """Determine whether the session cookie requires HTTPS."""

    return urlsplit(
        get_application_origin()
    ).scheme == "https"


def set_session_cookie(
    response: Response,
    token: str,
) -> None:
    """Attach the authentication session cookie."""

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=int(
            SESSION_LIFETIME.total_seconds()
        ),
        httponly=True,
        secure=session_cookie_secure(),
        samesite="lax",
        path="/",
    )


def clear_session_cookie(
    response: Response,
) -> None:
    """Remove the authentication session cookie."""

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=session_cookie_secure(),
        samesite="lax",
        path="/",
    )