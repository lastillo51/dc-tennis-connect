"""Authentication boundary for protected scheduling routes."""

from fastapi import HTTPException, status


def get_current_player_id() -> int:
    """Reject protected requests until authentication exists."""

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
    )