"""Frontend regression tests for player profile and discovery."""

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


@pytest.mark.parametrize(
    "path",
    [
        "/web/profile",
        "/web/players",
    ],
)
def test_player_pages_render(client, path):
    response = client.get(path)

    assert response.status_code == 200

    assert "text/html" in response.headers["content-type"]


@pytest.mark.parametrize(
    "path",
    [
        "/web/profile",
        "/web/players",
    ],
)
def test_player_pages_disable_caching(client, path):
    response = client.get(path)

    assert response.headers["cache-control"] == "no-store"


def test_profile_page_contains_form(client):
    response = client.get("/web/profile")

    assert 'id="player-profile-form"' in response.text
    assert 'id="skill-level"' in response.text
    assert 'id="playing-preference"' in response.text
    assert 'id="player-bio"' in response.text


def test_profile_visibility_control_exists(client):
    response = client.get("/web/profile")

    assert 'id="profile-discoverable"' in response.text
    assert "private by default" in response.text


def test_profile_visibility_not_prechecked():
    source = (
        TEMPLATE_DIR / "players" / "profile.html"
    ).read_text(encoding="utf-8")

    checkbox = source.split(
        'id="profile-discoverable"',
        1,
    )[1].split(">", 1)[0]

    assert "checked" not in checkbox


def test_profile_form_initially_disabled(client):
    response = client.get("/web/profile")

    assert 'id="profile-fields" disabled' in response.text


def test_profile_text_limits(client):
    response = client.get("/web/profile")

    assert 'maxlength="200"' in response.text
    assert 'maxlength="500"' in response.text


def test_profile_character_counters(client):
    response = client.get("/web/profile")

    assert 'id="availability-count"' in response.text
    assert 'id="bio-count"' in response.text


def test_discovery_page_contains_filters(client):
    response = client.get("/web/players")

    assert 'id="filter-skill"' in response.text
    assert 'id="filter-preference"' in response.text
    assert 'id="player-page-size"' in response.text


def test_discovery_page_contains_pagination(client):
    response = client.get("/web/players")

    assert 'id="previous-player-page"' in response.text
    assert 'id="next-player-page"' in response.text
    assert 'id="player-page-summary"' in response.text


def test_discovery_filters_initially_disabled(client):
    response = client.get("/web/players")

    assert 'id="player-filter-fields" disabled' in response.text


def test_discovery_page_has_results_container(client):
    response = client.get("/web/players")

    assert 'id="player-results"' in response.text
    assert 'aria-busy="true"' in response.text


@pytest.mark.parametrize(
    "path",
    [
        "/web/profile",
        "/web/players",
    ],
)
def test_pages_load_player_javascript(client, path):
    response = client.get(path)

    assert "/static/js/players.js" in response.text


@pytest.mark.parametrize(
    "path",
    [
        "/web/profile",
        "/web/players",
    ],
)
def test_pages_load_player_stylesheet(client, path):
    response = client.get(path)

    assert "/static/css/players.css" in response.text


@pytest.mark.parametrize(
    "path",
    [
        "/static/js/players.js",
        "/static/css/players.css",
    ],
)
def test_player_static_assets_available(client, path):
    response = client.get(path)

    assert response.status_code == 200
    assert response.content


def test_player_navigation_links_present(client):
    response = client.get("/web/profile")

    assert 'href="/web/profile"' in response.text
    assert 'href="/web/players"' in response.text


def test_javascript_uses_profile_api():
    source = (
        STATIC_DIR / "js" / "players.js"
    ).read_text(encoding="utf-8")

    assert "/players/me/profile" in source
    assert "/players/discover" in source


def test_javascript_reuses_authentication():
    source = (
        STATIC_DIR / "js" / "players.js"
    ).read_text(encoding="utf-8")

    assert "/auth/me" in source
    assert "/auth/csrf" in source
    assert "X-CSRF-Token" in source


def test_javascript_uses_safe_dom_rendering():
    source = (
        STATIC_DIR / "js" / "players.js"
    ).read_text(encoding="utf-8")

    assert "textContent" in source
    assert "createElement" in source

    for unsafe_operation in (
        ".innerHTML",
        ".outerHTML",
        "insertAdjacentHTML",
        "document.write(",
        "eval(",
    ):
        assert unsafe_operation not in source


def test_javascript_does_not_persist_credentials():
    source = (
        STATIC_DIR / "js" / "players.js"
    ).read_text(encoding="utf-8")

    assert "localStorage" not in source
    assert "sessionStorage" not in source
    assert "document.cookie" not in source


def test_javascript_uses_same_origin_requests():
    source = (
        STATIC_DIR / "js" / "players.js"
    ).read_text(encoding="utf-8")

    assert 'credentials: "same-origin"' in source
    assert 'cache: "no-store"' in source


def test_player_styles_include_responsive_layout():
    source = (
        STATIC_DIR / "css" / "players.css"
    ).read_text(encoding="utf-8")

    assert "@media" in source
    assert "grid-template-columns" in source
    assert "focus-visible" in source


def test_frontend_routes_excluded_from_openapi():
    paths = app.openapi()["paths"]

    assert "/web/profile" not in paths
    assert "/web/players" not in paths

    assert "/players/me/profile" in paths
    assert "/players/discover" in paths