"""Scheduling frontend regression tests."""

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api.schemas.court import (
    Court,
    CourtLocation,
)
from app.db.session import get_db
from app.main import app


APP_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture
def fictional_court():
    return Court(
        id=123,
        name="Fictional Scheduling Facility",
        location=CourtLocation(
            address="Fictional Address, Washington, DC",
        ),
        number_of_courts=2,
        public_access=True,
        reservation_required=None,
    )


@pytest.fixture
def client():
    original_overrides = (
        app.dependency_overrides.copy()
    )

    def override_db():
        yield None

    app.dependency_overrides[get_db] = override_db

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            original_overrides
        )


@pytest.fixture
def schedule_response(client, fictional_court):
    with patch(
        "app.web.routes.get_court_by_id",
        return_value=fictional_court,
    ):
        return client.get(
            f"/web/courts/{fictional_court.id}/schedule"
        )


def test_schedule_page_returns_html(
    schedule_response,
):
    assert schedule_response.status_code == 200

    assert "text/html" in (
        schedule_response.headers["content-type"]
    )


def test_schedule_page_displays_facility(
    schedule_response,
    fictional_court,
):
    assert fictional_court.name in (
        schedule_response.text
    )

    assert fictional_court.location.address in (
        schedule_response.text
    )


def test_schedule_page_contains_court_identifier(
    schedule_response,
):
    assert 'data-court-id="123"' in (
        schedule_response.text
    )


def test_schedule_page_disables_caching(
    schedule_response,
):
    assert (
        schedule_response.headers["cache-control"]
        == "no-store"
    )


def test_schedule_page_contains_date_selector(
    schedule_response,
):
    assert 'id="schedule-date"' in (
        schedule_response.text
    )

    assert 'type="date"' in schedule_response.text


def test_schedule_page_contains_unit_selector(
    schedule_response,
):
    assert 'id="schedule-unit"' in (
        schedule_response.text
    )


def test_schedule_page_contains_slot_container(
    schedule_response,
):
    assert 'id="schedule-slots"' in (
        schedule_response.text
    )


def test_schedule_page_contains_booking_control(
    schedule_response,
):
    assert 'id="confirm-booking"' in (
        schedule_response.text
    )


def test_schedule_page_contains_availability_notice(
    schedule_response,
):
    html = " ".join(
        schedule_response.text.split()
    )

    assert "not verified official operating hours" in html

    assert (
        "guarantee physical court availability"
        in html
    )


def test_unknown_facility_schedule_returns_404(
    client,
):
    with patch(
        "app.web.routes.get_court_by_id",
        return_value=None,
    ):
        response = client.get(
            "/web/courts/999999/schedule"
        )

    assert response.status_code == 404


def test_invalid_schedule_identifier_returns_422(
    client,
):
    response = client.get(
        "/web/courts/invalid/schedule"
    )

    assert response.status_code == 422


def test_schedule_page_escapes_facility_name(
    client,
    fictional_court,
):
    unsafe_name = "<script>alert('test')</script>"

    modified = fictional_court.model_copy(
        update={"name": unsafe_name}
    )

    with patch(
        "app.web.routes.get_court_by_id",
        return_value=modified,
    ):
        response = client.get(
            "/web/courts/123/schedule"
        )

    assert response.status_code == 200
    assert unsafe_name not in response.text
    assert "&lt;script&gt;" in response.text


def test_court_detail_links_to_schedule(
    client,
    fictional_court,
):
    with patch(
        "app.web.routes.get_court_by_id",
        return_value=fictional_court,
    ):
        response = client.get(
            "/web/courts/123"
        )

    assert response.status_code == 200

    assert (
        'href="/web/courts/123/schedule"'
        in response.text
    )


def test_bookings_dashboard_returns_html(
    client,
):
    response = client.get("/web/bookings")

    assert response.status_code == 200

    assert "text/html" in (
        response.headers["content-type"]
    )


def test_bookings_dashboard_disables_caching(
    client,
):
    response = client.get("/web/bookings")

    assert (
        response.headers["cache-control"]
        == "no-store"
    )


def test_bookings_dashboard_contains_empty_shell(
    client,
):
    response = client.get("/web/bookings")

    assert (
        'id="upcoming-bookings"'
        in response.text
    )

    assert (
        'id="booking-history"'
        in response.text
    )


def test_bookings_dashboard_contains_capacity_fields(
    client,
):
    response = client.get("/web/bookings")

    assert (
        'id="future-booking-count"'
        in response.text
    )

    assert (
        'id="remaining-booking-count"'
        in response.text
    )


def test_account_page_links_to_bookings(
    client,
):
    response = client.get("/web/account")

    assert response.status_code == 200

    assert 'href="/web/bookings"' in (
        response.text
    )

    assert "My community bookings" in (
        response.text
    )


@pytest.mark.parametrize(
    "path",
    [
        "/static/js/scheduling.js",
        "/static/css/scheduling.css",
    ],
)
def test_scheduling_assets_are_served(
    client,
    path,
):
    response = client.get(path)

    assert response.status_code == 200
    assert response.content


def test_schedule_page_loads_required_assets(
    schedule_response,
):
    assert (
        'src="/static/js/scheduling.js"'
        in schedule_response.text
    )

    assert (
        'href="/static/css/scheduling.css"'
        in schedule_response.text
    )


def test_dashboard_loads_required_assets(
    client,
):
    response = client.get("/web/bookings")

    assert (
        'src="/static/js/scheduling.js"'
        in response.text
    )

    assert (
        'href="/static/css/scheduling.css"'
        in response.text
    )


def test_login_page_does_not_load_scheduling_script(
    client,
):
    response = client.get("/web/login")

    assert (
        'src="/static/js/scheduling.js"'
        not in response.text
    )


@pytest.fixture
def javascript():
    return (
        APP_DIR / "static/js/scheduling.js"
    ).read_text(encoding="utf-8")


def test_scheduling_avoids_unsafe_html_insertion(
    javascript,
):
    assert ".innerHTML" not in javascript
    assert ".outerHTML" not in javascript
    assert "insertAdjacentHTML" not in javascript
    assert ".textContent" in javascript


def test_scheduling_does_not_store_tokens(
    javascript,
):
    assert "localStorage" not in javascript
    assert "sessionStorage" not in javascript
    assert "document.cookie" not in javascript


def test_scheduling_uses_same_origin_credentials(
    javascript,
):
    assert (
        'credentials: "same-origin"'
        in javascript
    )


def test_scheduling_retrieves_csrf_token(
    javascript,
):
    assert '"/auth/csrf"' in javascript
    assert '"X-CSRF-Token"' in javascript


def test_scheduling_does_not_submit_player_identity(
    javascript,
):
    assert "player_id:" not in javascript


def test_scheduling_uses_eastern_timezone(
    javascript,
):
    assert '"America/New_York"' in javascript


def test_scheduling_uses_protected_booking_endpoint(
    javascript,
):
    assert '"/bookings/me"' in javascript


def test_scheduling_supports_booking_mutations(
    javascript,
):
    assert 'method: "POST"' in javascript
    assert 'method: "DELETE"' in javascript


def test_scheduling_handles_conflicts(
    javascript,
):
    assert "response.status === 409" in javascript


def test_scheduling_handles_expired_authentication(
    javascript,
):
    assert "response.status === 401" in javascript


def test_scheduling_rejects_stale_responses(
    javascript,
):
    assert "requestVersion" in javascript
    assert "version !== requestVersion" in javascript

def test_dashboard_checks_account_identity_before_rendering(
    javascript,
):
    assert (
        "const initialAccount = await getAccount()"
        in javascript
    )

    assert (
        "account.id !== initialAccount.id"
        in javascript
    )


def test_dashboard_clears_private_information_on_pagehide(
    javascript,
):
    assert '"pagehide"' in javascript
    assert "clearPrivateInformation" in javascript