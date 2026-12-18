"""Authenticated player profile and discovery API tests."""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import (
    Player,
    PlayerProfile,
)
from app.db.session import get_database_url
from app.main import app


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)


ORIGIN = "http://127.0.0.1:8000"

PASSWORD = "Fictional-Tennis-Test-Password-2026!"


@pytest.fixture
def api_environment(
    monkeypatch,
    test_engine,
):
    """Configure local HTTP authentication for API tests."""

    monkeypatch.setenv(
        "AUTH_ALLOW_LOCAL_HTTP",
        "1",
    )

    monkeypatch.setenv(
        "AUTH_APPLICATION_ORIGIN",
        ORIGIN,
    )

    assert get_database_url().database == "dc_tennis_test"

    assert test_engine.url.database == "dc_tennis_test"

    # Real API requests commit their own transactions.
    # Track only the fictional accounts created here.
    emails = []

    try:
        yield emails

    finally:
        if emails:
            with Session(test_engine) as db:
                with db.begin():
                    db.execute(
                        delete(Player).where(
                            Player.email.in_(emails)
                        )
                    )


def register_player(
    client,
    emails,
    name,
):
    email = (
        f"players-api-{uuid4().hex}@example.test"
    )

    emails.append(email)

    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "display_name": name,
        },
        headers={"Origin": ORIGIN},
    )

    assert response.status_code in (200, 201), (
        response.status_code,
        response.text,
    )

    response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": PASSWORD,
        },
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 200, (
        response.status_code,
        response.text,
    )

    account = client.get("/auth/me")

    assert account.status_code == 200

    return account.json()


def csrf_headers(client):
    response = client.get("/auth/csrf")

    assert response.status_code == 200

    return {
        "Origin": ORIGIN,
        "X-CSRF-Token": response.json()["csrf_token"],
    }


def profile_payload(**overrides):
    data = {
        "skill_level": "intermediate",
        "playing_preference": "singles",
        "bio": "Fictional practice partner.",
        "availability_description": "Weekends",
        "discoverable": True,
    }

    data.update(overrides)

    return data


def save_profile(client, **overrides):
    response = client.put(
        "/players/me/profile",
        json=profile_payload(**overrides),
        headers=csrf_headers(client),
    )

    assert response.status_code == 200, (
        response.status_code,
        response.text,
    )

    return response.json()


@pytest.fixture
def player_clients(api_environment):
    """Create independent authenticated browser sessions."""

    with (
        TestClient(app, base_url=ORIGIN) as first,
        TestClient(app, base_url=ORIGIN) as second,
    ):
        account_a = register_player(
            first,
            api_environment,
            "Player API A",
        )

        account_b = register_player(
            second,
            api_environment,
            "Player API B",
        )

        yield (
            first,
            second,
            account_a,
            account_b,
        )


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/players/me/profile"),
        ("GET", "/players/discover"),
        ("GET", "/players/1/profile"),
    ],
)
def test_anonymous_reads_rejected(
    api_environment,
    method,
    path,
):
    with TestClient(
        app,
        base_url=ORIGIN,
    ) as client:
        response = client.request(
            method,
            path,
        )

    assert response.status_code == 401


def test_anonymous_profile_update_rejected(
    api_environment,
):
    with TestClient(
        app,
        base_url=ORIGIN,
    ) as client:
        response = client.put(
            "/players/me/profile",
            json=profile_payload(),
            headers={"Origin": ORIGIN},
        )

    assert response.status_code in (401, 403)


def test_missing_own_profile_returns_404(
    player_clients,
):
    first, _, _, _ = player_clients

    response = first.get(
        "/players/me/profile"
    )

    assert response.status_code == 404


def test_create_and_retrieve_own_profile(
    player_clients,
):
    first, _, account, _ = player_clients

    created = save_profile(
        first,
        discoverable=False,
    )

    assert created["player_id"] == account["id"]
    assert created["discoverable"] is False

    response = first.get(
        "/players/me/profile"
    )

    assert response.status_code == 200
    assert response.json() == created


def test_update_profile(
    player_clients,
):
    first, _, _, _ = player_clients

    save_profile(first)

    updated = save_profile(
        first,
        skill_level="advanced",
        playing_preference="doubles",
        discoverable=False,
    )

    assert updated["skill_level"] == "advanced"

    assert updated["playing_preference"] == "doubles"

    assert updated["discoverable"] is False


def test_profile_update_private_by_default(
    player_clients,
):
    first, _, _, _ = player_clients

    payload = profile_payload()

    del payload["discoverable"]

    response = first.put(
        "/players/me/profile",
        json=payload,
        headers=csrf_headers(first),
    )

    assert response.status_code == 200
    assert response.json()["discoverable"] is False


def test_missing_csrf_rejected(
    player_clients,
):
    first, _, _, _ = player_clients

    response = first.put(
        "/players/me/profile",
        json=profile_payload(),
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 403


def test_invalid_csrf_rejected(
    player_clients,
):
    first, _, _, _ = player_clients

    response = first.put(
        "/players/me/profile",
        json=profile_payload(),
        headers={
            "Origin": ORIGIN,
            "X-CSRF-Token": "invalid-token",
        },
    )

    assert response.status_code == 403


def test_untrusted_origin_rejected(
    player_clients,
):
    first, _, _, _ = player_clients

    headers = csrf_headers(first)

    headers["Origin"] = "https://untrusted.example"

    response = first.put(
        "/players/me/profile",
        json=profile_payload(),
        headers=headers,
    )

    assert response.status_code == 403


def test_missing_origin_rejected(
    player_clients,
):
    first, _, _, _ = player_clients

    headers = csrf_headers(first)

    del headers["Origin"]

    response = first.put(
        "/players/me/profile",
        json=profile_payload(),
        headers=headers,
    )

    assert response.status_code == 403


def test_another_players_csrf_token_rejected(
    player_clients,
):
    first, second, _, _ = player_clients

    response = first.put(
        "/players/me/profile",
        json=profile_payload(),
        headers=csrf_headers(second),
    )

    assert response.status_code == 403


def test_player_identity_spoofing_rejected(
    player_clients,
):
    first, second, _, account_b = player_clients

    response = first.put(
        "/players/me/profile",
        json=profile_payload(
            player_id=account_b["id"],
        ),
        headers=csrf_headers(first),
    )

    assert response.status_code == 422

    assert second.get(
        "/players/me/profile"
    ).status_code == 404


def test_discovery_returns_visible_player(
    player_clients,
):
    first, second, account_a, account_b = player_clients

    save_profile(first)
    save_profile(second)

    response = first.get(
        "/players/discover",
        params={"limit": 50},
    )

    assert response.status_code == 200

    ids = {
        item["player_id"]
        for item in response.json()["items"]
    }

    assert account_b["id"] in ids
    assert account_a["id"] not in ids


def test_private_profile_not_discoverable(
    player_clients,
):
    first, second, _, account_b = player_clients

    save_profile(
        second,
        discoverable=False,
    )

    response = first.get(
        "/players/discover",
        params={"limit": 50},
    )

    assert response.status_code == 200

    assert account_b["id"] not in {
        item["player_id"]
        for item in response.json()["items"]
    }

    direct = first.get(
        f"/players/{account_b['id']}/profile"
    )

    assert direct.status_code == 404


def test_public_profile_response_allowlist(
    player_clients,
):
    first, second, _, account_b = player_clients

    save_profile(second)

    response = first.get(
        f"/players/{account_b['id']}/profile"
    )

    assert response.status_code == 200

    assert set(response.json()) == {
        "player_id",
        "display_name",
        "skill_level",
        "playing_preference",
        "availability_description",
        "bio",
    }


def test_revoking_discoverability(
    player_clients,
):
    first, second, _, account_b = player_clients

    save_profile(second)

    path = (
        f"/players/{account_b['id']}/profile"
    )

    assert first.get(path).status_code == 200

    save_profile(
        second,
        discoverable=False,
    )

    assert first.get(path).status_code == 404


def test_private_and_missing_profiles_same_response(
    player_clients,
):
    first, second, _, account_b = player_clients

    save_profile(
        second,
        discoverable=False,
    )

    private = first.get(
        f"/players/{account_b['id']}/profile"
    )

    missing = first.get(
        "/players/2147483647/profile"
    )

    assert private.status_code == 404
    assert missing.status_code == 404

    assert private.json() == missing.json()


def test_discovery_filters(
    player_clients,
):
    first, second, _, account_b = player_clients

    save_profile(
        second,
        skill_level="advanced",
        playing_preference="doubles",
    )

    response = first.get(
        "/players/discover",
        params={
            "skill_level": "advanced",
            "playing_preference": "doubles",
            "limit": 50,
        },
    )

    assert response.status_code == 200

    items = response.json()["items"]

    assert account_b["id"] in {
        item["player_id"]
        for item in items
    }

    assert all(
        item["skill_level"] == "advanced"
        and item["playing_preference"] == "doubles"
        for item in items
    )


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 51},
        {"offset": -1},
        {"offset": 10001},
        {"skill_level": "invalid"},
        {"playing_preference": "invalid"},
    ],
)
def test_invalid_discovery_parameters(
    player_clients,
    params,
):
    first, _, _, _ = player_clients

    response = first.get(
        "/players/discover",
        params=params,
    )

    assert response.status_code == 422


def test_discovery_pagination_contract(
    player_clients,
):
    first, second, _, _ = player_clients

    save_profile(second)

    response = first.get(
        "/players/discover",
        params={
            "limit": 1,
            "offset": 0,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["limit"] == 1
    assert data["offset"] == 0
    assert len(data["items"]) == 1

    assert data["has_more"] == (
        data["total"] > 1
    )


def test_profile_responses_disable_caching(
    player_clients,
):
    first, second, _, account_b = player_clients

    save_profile(first)
    save_profile(second)

    for path in (
        "/players/me/profile",
        "/players/discover",
        f"/players/{account_b['id']}/profile",
    ):
        response = first.get(path)

        assert response.status_code == 200

        assert (
            response.headers["cache-control"]
            == "no-store"
        )


def test_logout_prevents_player_api_access(
    player_clients,
):
    first, _, _, _ = player_clients

    save_profile(first)

    response = first.post(
        "/auth/logout",
        headers=csrf_headers(first),
    )

    assert response.status_code in (200, 204)

    assert first.get(
        "/players/me/profile"
    ).status_code == 401

    assert first.get(
        "/players/discover"
    ).status_code == 401