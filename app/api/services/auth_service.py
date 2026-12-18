"""Transactional player authentication services."""

from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas.auth import (
    PlayerLogin,
    PlayerRegister,
    PlayerResponse,
)
from app.api.services.password_service import (
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.api.services.session_tokens import (
    SESSION_LIFETIME,
    digest_session_token,
    generate_csrf_token,
    generate_session_token,
)
from app.db.models import Player, PlayerSession


class AuthenticationError(Exception):
    """Authentication could not be completed."""


class RegistrationConflict(AuthenticationError):
    """Registration conflicts with an existing account."""


class InvalidCredentials(AuthenticationError):
    """The supplied credentials are invalid."""


class InvalidSession(AuthenticationError):
    """The authentication session is invalid."""


@dataclass(frozen=True)
class AuthenticatedSession:
    """Validated identity associated with a session."""

    session_id: int
    player_id: int
    csrf_token: str = field(repr=False)


@dataclass(frozen=True)
class LoginResult:
    """Successful login result."""

    player: PlayerResponse
    session_token: str = field(repr=False)
    csrf_token: str = field(repr=False)


# Used to reduce obvious timing differences between
# unknown accounts and accounts with invalid passwords.
DUMMY_PASSWORD_HASH = hash_password(
    generate_session_token()
)


def require_transaction(db: Session) -> None:
    """Require a caller-managed database transaction."""

    if not db.in_transaction():
        raise RuntimeError(
            "An active database transaction is required"
        )


def register_player(
    db: Session,
    request: PlayerRegister,
) -> PlayerResponse:
    """Create a registered player account."""

    require_transaction(db)

    encoded_password = hash_password(
        request.password.get_secret_value()
    )

    player = Player(
        email=request.email,
        display_name=request.display_name,
        password_hash=encoded_password,
        is_active=True,
    )

    try:
        with db.begin_nested():
            db.add(player)
            db.flush()

    except IntegrityError as exc:
        if (
            getattr(exc.orig, "sqlstate", None)
            == "23505"
            and getattr(
                getattr(exc.orig, "diag", None),
                "constraint_name",
                None,
            ) == "uq_players_email"
        ):
            raise RegistrationConflict(
                "Unable to register account"
            ) from exc

        raise

    db.refresh(player)

    return PlayerResponse.model_validate(player)


def login_player(
    db: Session,
    request: PlayerLogin,
) -> LoginResult:
    """Verify credentials and create a new session."""

    require_transaction(db)

    password = request.password.get_secret_value()

    player = db.scalar(
        select(Player)
        .where(Player.email == request.email)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if player is None:
        verify_password(
            password,
            DUMMY_PASSWORD_HASH,
        )

        raise InvalidCredentials(
            "Invalid email or password"
        )

    valid_password = verify_password(
        password,
        player.password_hash,
    )

    if not valid_password or not player.is_active:
        raise InvalidCredentials(
            "Invalid email or password"
        )

    if password_needs_rehash(
        player.password_hash
    ):
        player.password_hash = hash_password(
            password
        )

    now = datetime.now(timezone.utc)

    session_token = generate_session_token()
    csrf_token = generate_csrf_token()

    session = PlayerSession(
        player_id=player.id,
        token_digest=digest_session_token(
            session_token
        ),
        csrf_token=csrf_token,
        created_at=now,
        expires_at=now + SESSION_LIFETIME,
        revoked_at=None,
    )

    db.add(session)
    db.flush()

    return LoginResult(
        player=PlayerResponse.model_validate(player),
        session_token=session_token,
        csrf_token=csrf_token,
    )


def validate_session(
    db: Session,
    token: str,
    *,
    now: datetime | None = None,
) -> AuthenticatedSession:
    """Validate a session and return its trusted identity."""

    if (
        not isinstance(token, str)
        or not token
        or len(token) > 128
        or not token.isascii()
    ):
        raise InvalidSession(
            "Authentication required"
        )

    if now is None:
        now = datetime.now(timezone.utc)

    if (
        now.tzinfo is None
        or now.utcoffset() is None
    ):
        raise ValueError(
            "Timezone-aware datetime required"
        )

    session = db.scalar(
        select(PlayerSession)
        .join(
            Player,
            Player.id == PlayerSession.player_id,
        )
        .where(
            PlayerSession.token_digest
            == digest_session_token(token),
            PlayerSession.revoked_at.is_(None),
            PlayerSession.expires_at > now,
            Player.is_active.is_(True),
        )
        .execution_options(populate_existing=True)
    )

    if session is None:
        raise InvalidSession(
            "Authentication required"
        )

    return AuthenticatedSession(
        session_id=session.id,
        player_id=session.player_id,
        csrf_token=session.csrf_token,
    )


def get_authenticated_player(
    db: Session,
    player_id: int,
) -> PlayerResponse:
    """Return the authenticated player's account details."""

    player = db.get(
        Player,
        player_id,
        populate_existing=True,
    )

    if player is None or not player.is_active:
        raise InvalidSession(
            "Authentication required"
        )

    return PlayerResponse.model_validate(player)


def revoke_session(
    db: Session,
    *,
    session_id: int,
    player_id: int,
) -> None:
    """Revoke the authenticated player's current session."""

    require_transaction(db)

    session = db.scalar(
        select(PlayerSession)
        .where(
            PlayerSession.id == session_id,
            PlayerSession.player_id == player_id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if session is None:
        raise InvalidSession(
            "Authentication required"
        )

    if session.revoked_at is not None:
        return

    session.revoked_at = datetime.now(
        timezone.utc
    )

    db.flush()