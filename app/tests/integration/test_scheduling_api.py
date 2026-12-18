"""FastAPI scheduling endpoint and authorization tests."""

import os
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.dependencies.auth import (
    get_current_session,
)

from fastapi import HTTPException

from app.api.services.auth_service import (
    AuthenticatedSession,
)

from app.db.models import CommunityBooking, Player
from app.db.session import get_db
from app.main import app


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL tests",
)

@pytest.fixture
def scheduling_client(
    db_session,
    scheduling_data,
    monkeypatch,
):
    """Provide isolated scheduling API test identities."""

    origin = "http://127.0.0.1:8000"

    monkeypatch.setenv(
        "AUTH_ALLOW_LOCAL_HTTP",
        "1",
    )

    monkeypatch.setenv(
        "AUTH_APPLICATION_ORIGIN",
        origin,
    )

    db_session.commit()

    identity = {"player_id": None}

    test_csrf_token = "fictional-scheduling-csrf-token"

    original_overrides = (
        app.dependency_overrides.copy()
    )

    def override_get_db():
        try:
            yield db_session

        finally:
            if db_session.in_transaction():
                db_session.rollback()

    def override_session():
        if identity["player_id"] is None:
            raise HTTPException(
                status_code=401,
                detail="Authentication required",
            )

        return AuthenticatedSession(
            session_id=1,
            player_id=identity["player_id"],
            csrf_token=test_csrf_token,
        )

    app.dependency_overrides[get_db] = override_get_db

    app.dependency_overrides[
        get_current_session
    ] = override_session

    try:
        with TestClient(
            app,
            base_url=origin,
        ) as client:
            client.headers["Origin"] = origin

            def authenticate(player_id):
                identity["player_id"] = player_id

                client.headers["X-CSRF-Token"] = (
                    test_csrf_token
                )

            def anonymous():
                identity["player_id"] = None

                client.headers.pop(
                    "X-CSRF-Token",
                    None,
                )

            anonymous()

            yield client, authenticate, anonymous

    finally:
        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            original_overrides
        )


def booking_payload(data, **overrides):
    """Build a valid booking request."""

    payload = {
        "court_unit_id": data["unit_one_id"],
        "starts_at": data["starts_at"].isoformat(),
    }

    payload.update(overrides)

    return payload


def create_test_booking(client, data):
    response = client.post(
        "/bookings/",
        json=booking_payload(data),
    )

    assert response.status_code == 201, response.text

    return response.json()


def test_public_court_units(
    scheduling_client,
    scheduling_data,
):
    client, _, _ = scheduling_client
    data = scheduling_data

    response = client.get(
        f"/courts/{data['court_id']}/units"
    )

    assert response.status_code == 200

    units = response.json()

    assert len(units) == 2

    assert [
        unit["unit_number"] for unit in units
    ] == [1, 2]


def test_public_daily_schedule(
    scheduling_client,
    scheduling_data,
):
    client, _, _ = scheduling_client
    data = scheduling_data

    response = client.get(
        f"/courts/{data['court_id']}/schedule",
        params={
            "date": data["schedule_date"].isoformat()
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["timezone"] == "America/New_York"
    assert result["opening_time"] == "05:00"
    assert result["closing_time"] == "20:00"
    assert result["booking_duration_minutes"] == 60
    assert result["booking_interval_minutes"] == 30

    assert len(result["units"]) == 2

    assert len(
        result["units"][0]["available_starts"]
    ) == 29


def test_invalid_schedule_date_rejected(
    scheduling_client,
    scheduling_data,
):
    client, _, _ = scheduling_client
    data = scheduling_data

    response = client.get(
        f"/courts/{data['court_id']}/schedule",
        params={"date": "invalid-date"},
    )

    assert response.status_code == 422


def test_missing_schedule_date_rejected(
    scheduling_client,
    scheduling_data,
):
    client, _, _ = scheduling_client
    data = scheduling_data

    response = client.get(
        f"/courts/{data['court_id']}/schedule"
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "endpoint",
    ["units", "schedule"],
)
def test_unknown_facility_returns_404(
    scheduling_client,
    scheduling_data,
    endpoint,
):
    client, _, _ = scheduling_client

    response = client.get(
        f"/courts/2147483647/{endpoint}",
        params={
            "date": (
                scheduling_data["schedule_date"]
                .isoformat()
            )
        },
    )

    assert response.status_code == 404


def test_anonymous_booking_creation_rejected(
    scheduling_client,
    scheduling_data,
    db_session,
):
    client, _, _ = scheduling_client

    response = client.post(
        "/bookings/",
        json=booking_payload(scheduling_data),
    )

    assert response.status_code == 401

    count = db_session.scalar(
        select(func.count())
        .select_from(CommunityBooking)
        .where(
            CommunityBooking.court_unit_id
            == scheduling_data["unit_one_id"]
        )
    )

    assert count == 0


def test_anonymous_personal_bookings_rejected(
    scheduling_client,
):
    client, _, _ = scheduling_client

    response = client.get("/bookings/me")

    assert response.status_code == 401


def test_anonymous_cancellation_rejected(
    scheduling_client,
):
    client, _, _ = scheduling_client

    response = client.delete("/bookings/1")

    assert response.status_code == 401


def test_authenticated_booking_creation(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    booking = create_test_booking(client, data)

    assert booking["status"] == "confirmed"
    assert booking["court_unit_id"] == data["unit_one_id"]
    assert booking["cancelled_at"] is None

    assert "password_hash" not in booking
    assert "email" not in booking
    assert "player_id" not in booking


@pytest.mark.parametrize(
    "field, value",
    [
        ("player_id", 999),
        ("status", "cancelled"),
        ("ends_at", "2030-01-01T12:00:00Z"),
        ("cancelled_at", "2030-01-01T12:00:00Z"),
        ("password_hash", "unauthorized-value"),
    ],
)
def test_unauthorized_request_fields_rejected(
    scheduling_client,
    scheduling_data,
    field,
    value,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    response = client.post(
        "/bookings/",
        json=booking_payload(
            data,
            **{field: value},
        ),
    )

    assert response.status_code == 422


def test_naive_booking_timestamp_rejected(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    response = client.post(
        "/bookings/",
        json=booking_payload(
            data,
            starts_at=(
                data["starts_at"]
                .replace(tzinfo=None)
                .isoformat()
            ),
        ),
    )

    assert response.status_code == 422


def test_invalid_booking_interval_returns_422(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    response = client.post(
        "/bookings/",
        json=booking_payload(
            data,
            starts_at=(
                data["starts_at"]
                + timedelta(minutes=15)
            ).isoformat(),
        ),
    )

    assert response.status_code == 422


def test_conflicting_booking_returns_409(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    create_test_booking(client, data)

    authenticate(data["player_two_id"])

    response = client.post(
        "/bookings/",
        json=booking_payload(data),
    )

    assert response.status_code == 409


def test_personal_booking_conflict_returns_409(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    create_test_booking(client, data)

    response = client.post(
        "/bookings/",
        json=booking_payload(
            data,
            court_unit_id=data["unit_two_id"],
        ),
    )

    assert response.status_code == 409


def test_fourth_booking_returns_409(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    for offset in range(4):
        response = client.post(
            "/bookings/",
            json=booking_payload(
                data,
                starts_at=(
                    data["starts_at"]
                    + timedelta(hours=offset)
                ).isoformat(),
            ),
        )

        expected = 201 if offset < 3 else 409

        assert response.status_code == expected


def test_personal_bookings_are_private(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    first = create_test_booking(client, data)

    authenticate(data["player_two_id"])

    response = client.post(
        "/bookings/",
        json=booking_payload(
            data,
            court_unit_id=data["unit_two_id"],
        ),
    )

    assert response.status_code == 201

    authenticate(data["player_one_id"])

    response = client.get("/bookings/me")

    assert response.status_code == 200

    assert [
        booking["id"]
        for booking in response.json()
    ] == [first["id"]]


def test_owner_can_cancel_booking(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    booking = create_test_booking(client, data)

    response = client.delete(
        f"/bookings/{booking['id']}"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["cancelled_at"] is not None


def test_other_player_cannot_cancel_booking(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    booking = create_test_booking(client, data)

    authenticate(data["player_two_id"])

    response = client.delete(
        f"/bookings/{booking['id']}"
    )

    assert response.status_code == 403

    authenticate(data["player_one_id"])

    response = client.get("/bookings/me")

    assert response.status_code == 200
    assert response.json()[0]["status"] == "confirmed"


def test_unknown_booking_returns_404(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, _ = scheduling_client

    authenticate(
        scheduling_data["player_one_id"]
    )

    response = client.delete(
        "/bookings/2147483647"
    )

    assert response.status_code == 404


def test_inactive_player_returns_403(
    scheduling_client,
    scheduling_data,
    db_session,
):
    client, authenticate, _ = scheduling_client
    data = scheduling_data

    player = db_session.get(
        Player,
        data["player_one_id"],
    )

    player.is_active = False
    db_session.commit()

    authenticate(data["player_one_id"])

    response = client.post(
        "/bookings/",
        json=booking_payload(data),
    )

    assert response.status_code == 403


def test_public_schedule_preserves_player_privacy(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, anonymous = scheduling_client
    data = scheduling_data

    authenticate(data["player_one_id"])

    create_test_booking(client, data)

    anonymous()

    response = client.get(
        f"/courts/{data['court_id']}/schedule",
        params={
            "date": data["schedule_date"].isoformat()
        },
    )

    assert response.status_code == 200

    result = response.json()

    entries = result["units"][0]["bookings"]

    assert len(entries) == 1

    assert set(entries[0]) == {
        "court_unit_id",
        "starts_at",
        "ends_at",
    }

    assert "password_hash" not in response.text
    assert "example.test" not in response.text
    assert "player_id" not in response.text


def test_authentication_boundary_restored(
    scheduling_client,
    scheduling_data,
):
    client, authenticate, anonymous = scheduling_client

    authenticate(
        scheduling_data["player_one_id"]
    )

    assert client.get("/bookings/me").status_code == 200

    anonymous()

    assert client.get("/bookings/me").status_code == 401