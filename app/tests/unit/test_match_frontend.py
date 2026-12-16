"""Frontend regression tests for match coordination."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app


PROJECT_ROOT = Path(__file__).resolve().parents[3]

TEMPLATE_DIR = PROJECT_ROOT / "app" / "templates"

STATIC_DIR = PROJECT_ROOT / "app" / "static"


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def match_source():
    return (
        STATIC_DIR / "js" / "matches.js"
    ).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "path",
    [
        "/web/matches",
        "/web/matches/invite?recipient_id=1",
    ],
)
def test_match_pages_render(client, path):
    response = client.get(path)

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


@pytest.mark.parametrize(
    "path",
    [
        "/web/matches",
        "/web/matches/invite",
    ],
)
def test_match_pages_disable_caching(client, path):
    response = client.get(path)

    assert response.headers["cache-control"] == "no-store"


def test_invitation_page_contains_form(client):
    response = client.get("/web/matches/invite")

    assert 'id="match-invitation-form"' in response.text
    assert 'id="invitation-preference"' in response.text
    assert 'id="invitation-message"' in response.text
    assert 'id="invitation-booking"' in response.text


def test_invitation_form_initially_disabled(client):
    response = client.get("/web/matches/invite")

    assert 'id="invitation-fields" disabled' in response.text


def test_invitation_message_limit(client):
    response = client.get("/web/matches/invite")

    assert 'maxlength="500"' in response.text

    assert (
        'id="invitation-message-count"'
        in response.text
    )


def test_invitation_recipient_not_embedded(client):
    response = client.get(
        "/web/matches/invite?recipient_id=12345"
    )

    assert "Loading player..." in response.text


def test_invitation_booking_is_optional(client):
    response = client.get("/web/matches/invite")

    assert "Decide on a court later" in response.text


def test_dashboard_contains_match_filters(client):
    response = client.get("/web/matches")

    assert 'id="match-direction"' in response.text
    assert 'id="match-page-size"' in response.text

    for direction in (
        "all",
        "incoming",
        "outgoing",
    ):
        assert f'value="{direction}"' in response.text


def test_dashboard_filters_initially_disabled(client):
    response = client.get("/web/matches")

    assert (
        'id="match-filter-fields" disabled'
        in response.text
    )


def test_dashboard_contains_results_container(client):
    response = client.get("/web/matches")

    assert 'id="match-results"' in response.text
    assert 'aria-busy="true"' in response.text


def test_dashboard_contains_pagination(client):
    response = client.get("/web/matches")

    assert 'id="previous-match-page"' in response.text
    assert 'id="next-match-page"' in response.text
    assert 'id="match-page-summary"' in response.text


def test_dashboard_contains_action_status(client):
    response = client.get("/web/matches")

    assert 'id="match-action-status"' in response.text


def test_dashboard_contains_lifecycle_explanations(client):
    response = client.get("/web/matches")

    for status in (
        "Pending",
        "Accepted",
        "Declined",
        "Cancelled",
        "Completed",
        "Expired",
    ):
        assert status in response.text


@pytest.mark.parametrize(
    "path",
    [
        "/web/matches",
        "/web/matches/invite",
    ],
)
def test_match_pages_load_javascript(client, path):
    response = client.get(path)

    assert "/static/js/matches.js" in response.text


@pytest.mark.parametrize(
    "path",
    [
        "/web/matches",
        "/web/matches/invite",
    ],
)
def test_match_pages_load_stylesheet(client, path):
    response = client.get(path)

    assert "/static/css/matches.css" in response.text


@pytest.mark.parametrize(
    "path",
    [
        "/static/js/matches.js",
        "/static/css/matches.css",
    ],
)
def test_match_static_assets_available(client, path):
    response = client.get(path)

    assert response.status_code == 200
    assert response.content


def test_match_navigation_link_present(client):
    response = client.get("/web/matches")

    assert 'href="/web/matches"' in response.text


def test_player_directory_supports_invitations():
    source = (
        STATIC_DIR / "js" / "players.js"
    ).read_text(encoding="utf-8")

    assert "/web/matches/invite?" in source
    assert "Send match invitation" in source
    assert "recipient_id" in source


def test_match_javascript_reuses_authentication(match_source):
    assert "/auth/me" in match_source
    assert "/auth/csrf" in match_source
    assert "X-CSRF-Token" in match_source


def test_match_javascript_uses_existing_apis(match_source):
    for endpoint in (
        "/matches/",
        "/matches/me",
        "/bookings/me",
        "/players/",
    ):
        assert endpoint in match_source


def test_match_javascript_uses_safe_dom_rendering(match_source):
    assert "textContent" in match_source
    assert "createElement" in match_source

    for unsafe_operation in (
        ".innerHTML",
        ".outerHTML",
        "insertAdjacentHTML",
        "document.write(",
        "eval(",
    ):
        assert unsafe_operation not in match_source


def test_match_javascript_does_not_store_credentials(match_source):
    for storage in (
        "localStorage",
        "sessionStorage",
        "document.cookie",
    ):
        assert storage not in match_source


def test_match_requests_use_same_origin(match_source):
    assert 'credentials: "same-origin"' in match_source
    assert 'cache: "no-store"' in match_source
    assert 'redirect: "error"' in match_source


def test_match_javascript_uses_dc_timezone(match_source):
    assert "America/New_York" in match_source


def test_match_javascript_supports_all_statuses(match_source):
    for status in (
        "pending",
        "accepted",
        "declined",
        "cancelled",
        "completed",
        "expired",
    ):
        assert status in match_source


def test_match_javascript_contains_role_checks(match_source):
    assert "isSender" in match_source
    assert "isRecipient" in match_source
    assert "currentPlayerId" in match_source


def test_match_javascript_contains_booking_filter(match_source):
    assert 'booking.status === "confirmed"' in match_source
    assert "booking.starts_at" in match_source
    assert "Date.now()" in match_source


def test_match_javascript_bounds_pagination(match_source):
    assert "MAX_OFFSET = 10000" in match_source
    assert "[10, 20, 50]" in match_source


def test_match_javascript_handles_scheduling_conflicts(match_source):
    assert (
        "Player already has an overlapping accepted match"
        in match_source
    )

    assert (
        "Player already has an overlapping booking"
        in match_source
    )


def test_match_styles_support_responsive_layout():
    source = (
        STATIC_DIR / "css" / "matches.css"
    ).read_text(encoding="utf-8")

    assert "@media" in source
    assert "grid-template-columns" in source
    assert "focus-visible" in source


def test_scheduling_frontend_handles_match_conflict():
    source = (
        STATIC_DIR / "js" / "scheduling.js"
    ).read_text(encoding="utf-8")

    assert (
        "player already has an overlapping accepted match"
        in source.lower()
    )


def test_match_frontend_routes_excluded_from_openapi():
    paths = app.openapi()["paths"]

    assert "/web/matches" not in paths
    assert "/web/matches/invite" not in paths

    assert "/matches/" in paths
    assert "/matches/me" in paths