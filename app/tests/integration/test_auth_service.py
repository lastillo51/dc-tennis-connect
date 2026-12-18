"""PostgreSQL authentication service integration tests."""

import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.api.schemas.auth import (
    PlayerLogin,
    PlayerRegister,
)
from app.api.services.auth_service import (
    InvalidCredentials,
    InvalidSession,
    RegistrationConflict,
    get_authenticated_player,
    login_player,
    register_player,
    revoke_session,
    validate_session,
)
from app.api.services.password_service import (
    verify_password,
)
from app.api.services.session_tokens import (
    SESSION_LIFETIME,
    digest_session_token,
)
from app.db.models import Player, PlayerSession


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)


TEST_PASSWORD = "fictional authentication passphrase"


@pytest.fixture
def registration():
    return PlayerRegister(
        email=f"auth-{uuid4().hex}@example.test",
        display_name="Fictional Auth Player",
        password=TEST_PASSWORD,
    )


@pytest.fixture
def registered_player(db_session, registration):
    with db_session.begin():
        return register_player(
            db_session,
            registration,
        )


def credentials(registration, password=TEST_PASSWORD):
    return PlayerLogin(
        email=registration.email,
        password=password,
    )


@pytest.fixture
def logged_in(
    db_session,
    registration,
    registered_player,
):
    with db_session.begin():
        return login_player(
            db_session,
            credentials(registration),
        )


def test_registration_persists_password_hash(
    db_session,
    registered_player,
):
    player = db_session.get(
        Player,
        registered_player.id,
    )

    assert player is not None
    assert player.password_hash.startswith("$argon2id$")
    assert player.password_hash != TEST_PASSWORD

    assert verify_password(
        TEST_PASSWORD,
        player.password_hash,
    )


def test_registration_response_excludes_password(
    registered_player,
):
    assert set(
        registered_player.model_dump()
    ) == {
        "id",
        "email",
        "display_name",
        "is_active",
    }


def test_duplicate_registration_rejected(
    db_session,
    registration,
    registered_player,
):
    with pytest.raises(RegistrationConflict):
        with db_session.begin():
            register_player(
                db_session,
                registration,
            )

    count = db_session.scalar(
        select(func.count())
        .select_from(Player)
        .where(Player.email == registration.email)
    )

    assert count == 1


def test_registration_requires_transaction(
    db_session,
    registration,
):
    with pytest.raises(
        RuntimeError,
        match="active database transaction",
    ):
        register_player(
            db_session,
            registration,
        )


def test_valid_login_creates_session(
    db_session,
    logged_in,
):
    session = db_session.scalar(
        select(PlayerSession).where(
            PlayerSession.player_id
            == logged_in.player.id
        )
    )

    assert session is not None
    assert session.revoked_at is None

    assert (
        session.expires_at - session.created_at
        == SESSION_LIFETIME
    )


def test_only_session_digest_is_stored(
    db_session,
    logged_in,
):
    session = db_session.scalar(
        select(PlayerSession).where(
            PlayerSession.player_id
            == logged_in.player.id
        )
    )

    assert session.token_digest != (
        logged_in.session_token
    )

    assert session.token_digest == (
        digest_session_token(
            logged_in.session_token
        )
    )

    assert session.csrf_token == logged_in.csrf_token


def test_wrong_password_rejected(
    db_session,
    registration,
    registered_player,
):
    with pytest.raises(
        InvalidCredentials,
        match="Invalid email or password",
    ):
        with db_session.begin():
            login_player(
                db_session,
                credentials(
                    registration,
                    "incorrect fictional password",
                ),
            )

    count = db_session.scalar(
        select(func.count())
        .select_from(PlayerSession)
        .where(
            PlayerSession.player_id
            == registered_player.id
        )
    )

    assert count == 0


def test_unknown_email_rejected(
    db_session,
    registration,
):
    with pytest.raises(
        InvalidCredentials,
        match="Invalid email or password",
    ):
        with db_session.begin():
            login_player(
                db_session,
                credentials(registration),
            )


def test_inactive_player_cannot_login(
    db_session,
    registration,
    registered_player,
):
    with db_session.begin():
        player = db_session.get(
            Player,
            registered_player.id,
        )

        player.is_active = False

    with pytest.raises(InvalidCredentials):
        with db_session.begin():
            login_player(
                db_session,
                credentials(registration),
            )


def test_valid_session_resolves_player(
    db_session,
    logged_in,
):
    identity = validate_session(
        db_session,
        logged_in.session_token,
    )

    assert identity.player_id == logged_in.player.id

    assert identity.csrf_token == logged_in.csrf_token


@pytest.mark.parametrize(
    "token",
    [
        "",
        "unknown-session",
        "x" * 129,
        "\u2603",
    ],
)
def test_invalid_session_rejected(
    db_session,
    token,
):
    with pytest.raises(InvalidSession):
        validate_session(db_session, token)


def test_expired_session_rejected(
    db_session,
    logged_in,
):
    future = (
        datetime.now(timezone.utc)
        + timedelta(hours=25)
    )

    with pytest.raises(InvalidSession):
        validate_session(
            db_session,
            logged_in.session_token,
            now=future,
        )


def test_session_expiration_boundary(
    db_session,
    logged_in,
):
    session = db_session.scalar(
        select(PlayerSession).where(
            PlayerSession.token_digest
            == digest_session_token(
                logged_in.session_token
            )
        )
    )

    with pytest.raises(InvalidSession):
        validate_session(
            db_session,
            logged_in.session_token,
            now=session.expires_at,
        )


def test_revoked_session_rejected(
    db_session,
    logged_in,
):
    with db_session.begin():
        identity = validate_session(
            db_session,
            logged_in.session_token,
        )

        revoke_session(
            db_session,
            session_id=identity.session_id,
            player_id=identity.player_id,
        )

    with pytest.raises(InvalidSession):
        validate_session(
            db_session,
            logged_in.session_token,
        )


def test_inactive_player_session_rejected(
    db_session,
    logged_in,
):
    with db_session.begin():
        player = db_session.get(
            Player,
            logged_in.player.id,
        )

        player.is_active = False

    with pytest.raises(InvalidSession):
        validate_session(
            db_session,
            logged_in.session_token,
        )


def test_repeated_login_creates_distinct_sessions(
    db_session,
    registration,
    logged_in,
):
    with db_session.begin():
        second = login_player(
            db_session,
            credentials(registration),
        )

    assert (
        second.session_token
        != logged_in.session_token
    )

    assert (
        second.csrf_token
        != logged_in.csrf_token
    )


def test_logout_does_not_revoke_other_sessions(
    db_session,
    registration,
    logged_in,
):
    with db_session.begin():
        second = login_player(
            db_session,
            credentials(registration),
        )

        first_identity = validate_session(
            db_session,
            logged_in.session_token,
        )

        revoke_session(
            db_session,
            session_id=first_identity.session_id,
            player_id=first_identity.player_id,
        )

    assert validate_session(
        db_session,
        second.session_token,
    ).player_id == logged_in.player.id


def test_session_cannot_be_revoked_by_other_player(
    db_session,
    logged_in,
):
    with pytest.raises(InvalidSession):
        with db_session.begin():
            identity = validate_session(
                db_session,
                logged_in.session_token,
            )

            revoke_session(
                db_session,
                session_id=identity.session_id,
                player_id=-1,
            )

    assert validate_session(
        db_session,
        logged_in.session_token,
    ).player_id == logged_in.player.id


def test_account_information_is_safe(
    db_session,
    registered_player,
):
    account = get_authenticated_player(
        db_session,
        registered_player.id,
    )

    assert account.email == registered_player.email

    assert "password_hash" not in (
        account.model_dump()
    )


def test_registration_transaction_rolls_back(
    db_session,
    registration,
):
    with pytest.raises(
        RuntimeError,
        match="Simulated failure",
    ):
        with db_session.begin():
            register_player(
                db_session,
                registration,
            )

            raise RuntimeError("Simulated failure")

    assert db_session.scalar(
        select(Player).where(
            Player.email == registration.email
        )
    ) is None


def test_login_transaction_rolls_back(
    db_session,
    registration,
    registered_player,
):
    with pytest.raises(
        RuntimeError,
        match="Simulated failure",
    ):
        with db_session.begin():
            login_player(
                db_session,
                credentials(registration),
            )

            raise RuntimeError("Simulated failure")

    count = db_session.scalar(
        select(func.count())
        .select_from(PlayerSession)
        .where(
            PlayerSession.player_id
            == registered_player.id
        )
    )

    assert count == 0