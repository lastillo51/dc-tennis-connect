"""Cryptographically secure authentication session tokens."""

import hashlib
import hmac
import secrets
from datetime import timedelta


SESSION_LIFETIME = timedelta(hours=24)

SESSION_COOKIE_NAME = "dc_tennis_session"

TOKEN_BYTES = 32


def generate_session_token() -> str:
    """Generate a cryptographically random session token."""

    return secrets.token_urlsafe(TOKEN_BYTES)


def digest_session_token(token: str) -> str:
    """Return the SHA-256 digest of a session token."""

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def generate_csrf_token() -> str:
    """Generate a separate random CSRF token."""

    return secrets.token_urlsafe(TOKEN_BYTES)


def verify_csrf_token(
    supplied_token: str,
    expected_token: str,
) -> bool:
    """Compare CSRF tokens using a constant-time comparison."""

    if not isinstance(supplied_token, str):
        return False

    if not isinstance(expected_token, str):
        return False

    if not supplied_token or not expected_token:
        return False

    if len(supplied_token) > 128:
        return False

    return hmac.compare_digest(
        supplied_token.encode("utf-8"),
        expected_token.encode("utf-8"),
    )