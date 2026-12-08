"""Authentication API and CSRF integration tests."""

import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.dependencies.auth import get_auth_db
from app.api.services.session_tokens import (
    SESSION_COOKIE_NAME,
    digest_session_token,
)
from app.db.models import Player, PlayerSession
from app.db.session import get_db
from app.main import app


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)


ORIGIN = "http://127.0.0.1:8000"

TEST_PASSWORD = "fictional authentication passphrase"


@pytest.fixture
def auth_client(
    db_session,
    scheduling_data,
    monkeypatch,
):
    """Use real authentication with isolated database records."""

    monkeypatch.setenv(
        "AUTH_ALLOW_LOCAL_HTTP",
        "1",
    )

    monkeypatch.setenv(
        "AUTH_APPLICATION_ORIGIN",
        ORIGIN,
    )

    db_session.commit()

    original_overrides = (
        app.dependency_overrides.copy()
    )

    def override_db():
        try:
            yield db_session

        finally:
            if db_session.in_transaction():
                db_session.rollback()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_auth_db] = override_db

    try:
        with TestClient(
            app,
            base_url=ORIGIN,
        ) as client:
            client.headers["Origin"] = ORIGIN

            yield client

    finally:
        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            original_overrides
        )


@pytest.fixture
def account_data():
    return {
        "email": f"auth-{uuid4().hex}@example.test",
        "display_name": "Fictional API Player",
        "password": TEST_PASSWORD,
    }


def register_account(client, data):
    response = client.post(
        "/auth/register",
        json=data,
    )

    assert response.status_code == 201, response.text

    return response.json()


def login_account(client, data):
    response = client.post(
        "/auth/login",
        json={
            "email": data["email"],
            "password": data["password"],
        },
    )

    assert response.status_code == 200, response.text

    return response


def csrf_header(client):
    response = client.get("/auth/csrf")

    assert response.status_code == 200

    return {
        "X-CSRF-Token": response.json()["csrf_token"],
    }


@pytest.fixture
def authenticated_client(
    auth_client,
    account_data,
):
    register_account(
        auth_client,
        account_data,
    )

    login_account(
        auth_client,
        account_data,
    )

    return auth_client


def booking_payload(data):
    return {
        "court_unit_id": data["unit_one_id"],
        "starts_at": data["starts_at"].isoformat(),
    }


def test_registration_success(
    auth_client,
    account_data,
):
    account = register_account(
        auth_client,
        account_data,
    )

    assert account["email"] == account_data["email"]
    assert account["is_active"] is True
    assert "password_hash" not in account
    assert "password" not in account

    assert (
        SESSION_COOKIE_NAME
        not in auth_client.cookies
    )


def test_duplicate_registration_returns_409(
    auth_client,
    account_data,
):
    register_account(auth_client, account_data)

    response = auth_client.post(
        "/auth/register",
        json=account_data,
    )

    assert response.status_code == 409


def test_invalid_registration_does_not_echo_password(
    auth_client,
    account_data,
):
    password = "private-short"

    account_data["password"] = password

    response = auth_client.post(
        "/auth/register",
        json=account_data,
    )

    assert response.status_code == 422
    assert password not in response.text


@pytest.mark.parametrize(
    "field, value",
    [
        ("id", 999),
        ("is_active", True),
        ("password_hash", "unauthorized-value"),
    ],
)
def test_registration_rejects_unauthorized_fields(
    auth_client,
    account_data,
    field,
    value,
):
    account_data[field] = value

    response = auth_client.post(
        "/auth/register",
        json=account_data,
    )

    assert response.status_code == 422


def test_login_sets_session_cookie(
    auth_client,
    account_data,
):
    register_account(auth_client, account_data)

    response = login_account(
        auth_client,
        account_data,
    )

    cookie = response.headers["set-cookie"].lower()

    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "max-age=86400" in cookie
    assert "path=/" in cookie

    assert SESSION_COOKIE_NAME in auth_client.cookies

    assert "password_hash" not in response.json()
    assert "session_token" not in response.json()

    assert response.headers["cache-control"] == "no-store"


def test_invalid_credentials_are_generic(
    auth_client,
    account_data,
):
    register_account(auth_client, account_data)

    wrong_password = auth_client.post(
        "/auth/login",
        json={
            "email": account_data["email"],
            "password": "incorrect fictional password",
        },
    )

    unknown_email = auth_client.post(
        "/auth/login",
        json={
            "email": "unknown@example.test",
            "password": TEST_PASSWORD,
        },
    )

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401

    assert wrong_password.json() == unknown_email.json()


def test_invalid_login_does_not_echo_password(
    auth_client,
):
    password = "private-value-" + "x" * 129

    response = auth_client.post(
        "/auth/login",
        json={
            "email": "fictional@example.test",
            "password": password,
        },
    )

    assert response.status_code == 422
    assert password not in response.text


@pytest.mark.parametrize(
    "endpoint",
    [
        "/auth/me",
        "/auth/csrf",
        "/bookings/me",
    ],
)
def test_anonymous_read_rejected(
    auth_client,
    endpoint,
):
    response = auth_client.get(endpoint)

    assert response.status_code == 401


def test_authenticated_account_retrieval(
    authenticated_client,
    account_data,
):
    response = authenticated_client.get(
        "/auth/me"
    )

    assert response.status_code == 200

    assert (
        response.json()["email"]
        == account_data["email"]
    )

    assert "password_hash" not in response.json()


def test_csrf_token_retrieval(
    authenticated_client,
):
    response = authenticated_client.get(
        "/auth/csrf"
    )

    assert response.status_code == 200

    assert len(
        response.json()["csrf_token"]
    ) >= 43

    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "endpoint",
    [
        "/auth/register",
        "/auth/login",
    ],
)
def test_cross_origin_authentication_rejected(
    auth_client,
    account_data,
    endpoint,
):
    response = auth_client.post(
        endpoint,
        json=account_data,
        headers={
            "Origin": "https://untrusted.example.test",
        },
    )

    assert response.status_code == 403


def test_missing_origin_rejected(
    auth_client,
    account_data,
):
    auth_client.headers.pop("Origin", None)

    response = auth_client.post(
        "/auth/register",
        json=account_data,
    )

    assert response.status_code == 403


def test_non_json_authentication_rejected(
    auth_client,
):
    response = auth_client.post(
        "/auth/login",
        data={
            "email": "fictional@example.test",
            "password": TEST_PASSWORD,
        },
    )

    assert response.status_code == 415


def test_oversized_authentication_body_rejected(
    auth_client,
):
    response = auth_client.post(
        "/auth/login",
        content=b"x" * 17000,
        headers={
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 413


def test_logout_requires_csrf(
    authenticated_client,
):
    response = authenticated_client.post(
        "/auth/logout"
    )

    assert response.status_code == 403

    assert authenticated_client.get(
        "/auth/me"
    ).status_code == 200


def test_logout_rejects_invalid_csrf(
    authenticated_client,
):
    response = authenticated_client.post(
        "/auth/logout",
        headers={
            "X-CSRF-Token": "incorrect-token",
        },
    )

    assert response.status_code == 403


def test_logout_revokes_session(
    authenticated_client,
    db_session,
):
    client = authenticated_client

    original_token = client.cookies.get(
        SESSION_COOKIE_NAME
    )

    response = client.post(
        "/auth/logout",
        headers=csrf_header(client),
    )

    assert response.status_code == 204

    assert SESSION_COOKIE_NAME not in client.cookies

    session = db_session.scalar(
        select(PlayerSession).where(
            PlayerSession.token_digest
            == digest_session_token(original_token)
        )
    )

    assert session.revoked_at is not None

    db_session.rollback()

    # Attempt to replay the revoked cookie.
    client.cookies.set(
        SESSION_COOKIE_NAME,
        original_token,
    )

    assert client.get(
        "/auth/me"
    ).status_code == 401


def test_expired_session_returns_401(
    authenticated_client,
    db_session,
):
    token = authenticated_client.cookies.get(
        SESSION_COOKIE_NAME
    )

    with db_session.begin():
        session = db_session.scalar(
            select(PlayerSession).where(
                PlayerSession.token_digest
                == digest_session_token(token)
            )
        )

        now = datetime.now(timezone.utc)

        session.created_at = (
            now - timedelta(hours=25)
        )

        session.expires_at = (
            now - timedelta(hours=1)
        )

    response = authenticated_client.get(
        "/auth/me"
    )

    assert response.status_code == 401


def test_inactive_account_returns_401(
    authenticated_client,
    account_data,
    db_session,
):
    with db_session.begin():
        player = db_session.scalar(
            select(Player).where(
                Player.email == account_data["email"]
            )
        )

        player.is_active = False

    response = authenticated_client.get(
        "/auth/me"
    )

    assert response.status_code == 401


def test_booking_requires_csrf(
    authenticated_client,
    scheduling_data,
):
    response = authenticated_client.post(
        "/bookings/",
        json=booking_payload(scheduling_data),
    )

    assert response.status_code == 403


def test_booking_rejects_invalid_csrf(
    authenticated_client,
    scheduling_data,
):
    response = authenticated_client.post(
        "/bookings/",
        json=booking_payload(scheduling_data),
        headers={
            "X-CSRF-Token": "incorrect-token",
        },
    )

    assert response.status_code == 403


def test_booking_rejects_cross_origin(
    authenticated_client,
    scheduling_data,
):
    headers = csrf_header(authenticated_client)

    headers["Origin"] = (
        "https://untrusted.example.test"
    )

    response = authenticated_client.post(
        "/bookings/",
        json=booking_payload(scheduling_data),
        headers=headers,
    )

    assert response.status_code == 403


def test_authenticated_booking_creation(
    authenticated_client,
    scheduling_data,
):
    client = authenticated_client

    response = client.post(
        "/bookings/",
        json=booking_payload(scheduling_data),
        headers=csrf_header(client),
    )

    assert response.status_code == 201, response.text

    bookings = client.get("/bookings/me")

    assert bookings.status_code == 200
    assert len(bookings.json()) == 1


def test_booking_cancellation_requires_csrf(
    authenticated_client,
    scheduling_data,
):
    client = authenticated_client

    created = client.post(
        "/bookings/",
        json=booking_payload(scheduling_data),
        headers=csrf_header(client),
    )

    assert created.status_code == 201

    booking_id = created.json()["id"]

    response = client.delete(
        f"/bookings/{booking_id}"
    )

    assert response.status_code == 403


def test_authenticated_booking_cancellation(
    authenticated_client,
    scheduling_data,
):
    client = authenticated_client

    headers = csrf_header(client)

    created = client.post(
        "/bookings/",
        json=booking_payload(scheduling_data),
        headers=headers,
    )

    assert created.status_code == 201

    booking_id = created.json()["id"]

    response = client.delete(
        f"/bookings/{booking_id}",
        headers=headers,
    )

    assert response.status_code == 200

    assert response.json()["status"] == "cancelled"


def test_csrf_token_from_other_session_rejected(
    authenticated_client,
    account_data,
    scheduling_data,
):
    client = authenticated_client

    first_headers = csrf_header(client)

    login_account(client, account_data)

    response = client.post(
        "/bookings/",
        json=booking_payload(scheduling_data),
        headers=first_headers,
    )

    assert response.status_code == 403


def test_logout_prevents_further_bookings(
    authenticated_client,
    scheduling_data,
):
    client = authenticated_client

    headers = csrf_header(client)

    assert client.post(
        "/auth/logout",
        headers=headers,
    ).status_code == 204

    response = client.post(
        "/bookings/",
        json=booking_payload(scheduling_data),
        headers=headers,
    )

    assert response.status_code == 401


def test_real_authentication_enforces_booking_ownership(
    authenticated_client,
    scheduling_data,
):
    client = authenticated_client

    created = client.post(
        "/bookings/",
        json=booking_payload(scheduling_data),
        headers=csrf_header(client),
    )

    assert created.status_code == 201

    booking_id = created.json()["id"]

    second_account = {
        "email": f"auth-{uuid4().hex}@example.test",
        "display_name": "Second Fictional Player",
        "password": TEST_PASSWORD,
    }

    register_account(client, second_account)
    login_account(client, second_account)

    response = client.delete(
        f"/bookings/{booking_id}",
        headers=csrf_header(client),
    )

    assert response.status_code == 403

    personal = client.get("/bookings/me")

    assert personal.status_code == 200
    assert personal.json() == []