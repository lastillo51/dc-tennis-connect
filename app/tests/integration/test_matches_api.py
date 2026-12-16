"""Authentication and authorization tests for match routes."""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.db.models import MatchRequest, Player
from app.main import app
from app.tests.integration.test_players_api import (
    ORIGIN,
    api_environment,
    csrf_headers,
    register_player,
    save_profile,
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)


@pytest.fixture
def match_clients(api_environment, test_engine):
    """Create three independent authenticated clients."""

    accounts = []

    with (
        TestClient(app, base_url=ORIGIN) as first,
        TestClient(app, base_url=ORIGIN) as second,
        TestClient(app, base_url=ORIGIN) as third,
    ):
        try:
            for client, name in (
                (first, "Match API Sender"),
                (second, "Match API Recipient"),
                (third, "Match API Unrelated"),
            ):
                account = register_player(
                    client,
                    api_environment,
                    name,
                )

                accounts.append(account)

                save_profile(
                    client,
                    discoverable=True,
                )

            yield first, second, third, accounts

        finally:
            # Remove match records before the existing
            # authentication fixture deletes players.
            ids = [
                account["id"]
                for account in accounts
            ]

            if ids:
                with Session(test_engine) as db:
                    with db.begin():
                        db.execute(
                            delete(MatchRequest).where(
                                MatchRequest.sender_id.in_(ids),
                                MatchRequest.recipient_id.in_(ids),
                            )
                        )


def create_invitation(first, recipient_id, **overrides):
    payload = {
        "recipient_id": recipient_id,
        "playing_preference": "singles",
        "message": "Practice session?",
    }

    payload.update(overrides)

    return first.post(
        "/matches/",
        json=payload,
        headers=csrf_headers(first),
    )


@pytest.fixture
def pending_match(match_clients):
    first, second, third, accounts = match_clients

    response = create_invitation(
        first,
        accounts[1]["id"],
    )

    assert response.status_code == 201, response.text

    return (
        first,
        second,
        third,
        accounts,
        response.json()["id"],
    )


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/matches/me"),
        ("GET", "/matches/1"),
        ("POST", "/matches/"),
        ("POST", "/matches/1/accept"),
        ("POST", "/matches/1/decline"),
        ("POST", "/matches/1/cancel"),
        ("PUT", "/matches/1/booking"),
    ],
)
def test_anonymous_access_rejected(
    api_environment,
    method,
    path,
):
    with TestClient(app, base_url=ORIGIN) as client:
        response = client.request(
            method,
            path,
            json={
                "recipient_id": 1,
                "playing_preference": "singles",
                "booking_id": 1,
            } if method != "GET" else None,
            headers={"Origin": ORIGIN},
        )

    assert response.status_code == 401


def test_create_invitation(pending_match):
    first, _, _, accounts, match_id = pending_match

    response = first.get(f"/matches/{match_id}")

    assert response.status_code == 200

    data = response.json()

    assert data["sender"]["player_id"] == accounts[0]["id"]
    assert data["recipient"]["player_id"] == accounts[1]["id"]
    assert data["status"] == "pending"


def test_recipient_can_accept(pending_match):
    _, second, _, _, match_id = pending_match

    response = second.post(
        f"/matches/{match_id}/accept",
        headers=csrf_headers(second),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "accepted"


@pytest.mark.parametrize(
    "action",
    ["accept", "decline"],
)
def test_sender_cannot_respond(pending_match, action):
    first, _, _, _, match_id = pending_match

    response = first.post(
        f"/matches/{match_id}/{action}",
        headers=csrf_headers(first),
    )

    assert response.status_code == 403


def test_recipient_cannot_withdraw(pending_match):
    _, second, _, _, match_id = pending_match

    response = second.post(
        f"/matches/{match_id}/cancel",
        headers=csrf_headers(second),
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "method,suffix",
    [
        ("GET", ""),
        ("POST", "/accept"),
        ("POST", "/decline"),
        ("POST", "/cancel"),
        ("PUT", "/booking"),
    ],
)
def test_unrelated_player_rejected(
    pending_match,
    method,
    suffix,
):
    _, _, third, _, match_id = pending_match

    response = third.request(
        method,
        f"/matches/{match_id}{suffix}",
        headers=csrf_headers(third),
        json={"booking_id": 1} if method == "PUT" else None,
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "action",
    ["accept", "decline", "cancel"],
)
def test_missing_csrf_rejected(pending_match, action):
    first, second, _, _, match_id = pending_match

    client = first if action == "cancel" else second

    response = client.post(
        f"/matches/{match_id}/{action}",
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 403


def test_other_session_csrf_rejected(pending_match):
    first, second, _, _, match_id = pending_match

    response = second.post(
        f"/matches/{match_id}/accept",
        headers=csrf_headers(first),
    )

    assert response.status_code == 403


def test_untrusted_origin_rejected(pending_match):
    _, second, _, _, match_id = pending_match

    headers = csrf_headers(second)
    headers["Origin"] = "https://untrusted.example"

    response = second.post(
        f"/matches/{match_id}/accept",
        headers=headers,
    )

    assert response.status_code == 403


def test_sender_identity_spoofing_rejected(match_clients):
    first, _, _, accounts = match_clients

    response = create_invitation(
        first,
        accounts[1]["id"],
        sender_id=accounts[2]["id"],
    )

    assert response.status_code == 422


def test_client_cannot_set_match_status(match_clients):
    first, _, _, accounts = match_clients

    response = create_invitation(
        first,
        accounts[1]["id"],
        status="accepted",
    )

    assert response.status_code == 422


def test_duplicate_invitation_returns_conflict(pending_match):
    first, _, _, accounts, _ = pending_match

    response = create_invitation(
        first,
        accounts[1]["id"],
    )

    assert response.status_code == 409


def test_match_dashboard_is_private(pending_match):
    first, second, third, _, match_id = pending_match

    for client, direction in (
        (first, "outgoing"),
        (second, "incoming"),
    ):
        response = client.get(
            "/matches/me",
            params={"direction": direction},
        )

        assert response.status_code == 200

        assert match_id in {
            item["id"]
            for item in response.json()["items"]
        }

    response = third.get("/matches/me")

    assert response.status_code == 200
    assert response.json()["items"] == []


def test_response_fields_are_allowlisted(pending_match):
    first, _, _, _, match_id = pending_match

    response = first.get(f"/matches/{match_id}")

    assert response.status_code == 200

    data = response.json()

    assert set(data["sender"]) == {
        "player_id",
        "display_name",
    }

    assert set(data["recipient"]) == {
        "player_id",
        "display_name",
    }

    assert set(data) == {
        "id",
        "sender",
        "recipient",
        "playing_preference",
        "message",
        "status",
        "booking",
        "created_at",
        "updated_at",
        "responded_at",
        "cancelled_at",
        "completed_at",
        "expired_at",
    }

    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 51},
        {"offset": -1},
        {"offset": 10001},
        {"direction": "invalid"},
    ],
)
def test_invalid_pagination_rejected(match_clients, params):
    first, _, _, _ = match_clients

    response = first.get(
        "/matches/me",
        params=params,
    )

    assert response.status_code == 422


def test_declined_invitation_cannot_be_accepted(pending_match):
    _, second, _, _, match_id = pending_match

    response = second.post(
        f"/matches/{match_id}/decline",
        headers=csrf_headers(second),
    )

    assert response.status_code == 200

    response = second.post(
        f"/matches/{match_id}/accept",
        headers=csrf_headers(second),
    )

    assert response.status_code == 409


def test_logout_prevents_match_access(pending_match):
    first, _, _, _, match_id = pending_match

    response = first.post(
        "/auth/logout",
        headers=csrf_headers(first),
    )

    assert response.status_code in (200, 204)

    assert first.get("/matches/me").status_code == 401

    assert first.get(
        f"/matches/{match_id}"
    ).status_code == 401