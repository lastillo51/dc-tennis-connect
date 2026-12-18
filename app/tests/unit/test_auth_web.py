"""Authentication frontend regression tests."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app


APP_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize(
    "path",
    [
        "/web/register",
        "/web/login",
        "/web/account",
    ],
)
def test_authentication_pages_return_html(
    client,
    path,
):
    response = client.get(path)

    assert response.status_code == 200

    assert "text/html" in (
        response.headers["content-type"]
    )


@pytest.mark.parametrize(
    "path",
    [
        "/web/register",
        "/web/login",
        "/web/account",
    ],
)
def test_authentication_pages_disable_caching(
    client,
    path,
):
    response = client.get(path)

    assert response.headers["cache-control"] == (
        "no-store"
    )


def test_registration_form_exists(client):
    response = client.get("/web/register")

    assert 'id="register-form"' in response.text
    assert 'name="display_name"' in response.text
    assert 'name="email"' in response.text
    assert 'name="password"' in response.text
    assert 'name="confirm_password"' in response.text


def test_registration_password_requirements(client):
    response = client.get("/web/register")

    assert 'minlength="15"' in response.text
    assert 'maxlength="128"' in response.text
    assert 'autocomplete="new-password"' in response.text


def test_login_form_exists(client):
    response = client.get("/web/login")

    assert 'id="login-form"' in response.text
    assert 'name="email"' in response.text
    assert 'name="password"' in response.text
    assert 'autocomplete="current-password"' in (
        response.text
    )


def test_authentication_forms_use_post(client):
    for path in (
        "/web/register",
        "/web/login",
    ):
        response = client.get(path)

        assert 'method="post"' in response.text


def test_account_page_contains_empty_account_shell(
    client,
):
    response = client.get("/web/account")

    assert 'id="account-page"' in response.text
    assert 'id="account-information" hidden' in (
        response.text
    )

    assert 'id="account-email"></dd>' in response.text

    assert (
        'id="account-display-name"></dd>'
        in response.text
    )


def test_account_page_contains_logout_control(
    client,
):
    response = client.get("/web/account")

    assert 'id="account-logout"' in response.text


def test_guest_navigation_exists(client):
    response = client.get("/web/login")

    assert 'id="guest-navigation"' in response.text
    assert 'href="/web/register"' in response.text
    assert 'href="/web/login"' in response.text


def test_player_navigation_exists(client):
    response = client.get("/web/login")

    assert 'id="player-navigation"' in response.text
    assert 'id="navigation-logout"' in response.text
    assert 'href="/web/account"' in response.text


@pytest.mark.parametrize(
    "path",
    [
        "/static/js/auth.js",
        "/static/css/auth.css",
    ],
)
def test_authentication_assets_are_served(
    client,
    path,
):
    response = client.get(path)

    assert response.status_code == 200
    assert response.content


def test_base_template_loads_authentication_assets(
    client,
):
    response = client.get("/web/login")

    assert 'src="/static/js/auth.js"' in response.text
    assert 'href="/static/css/auth.css"' in response.text


def test_frontend_does_not_store_authentication_tokens():
    javascript = (
        APP_DIR / "static/js/auth.js"
    ).read_text(encoding="utf-8")

    assert "localStorage" not in javascript
    assert "sessionStorage" not in javascript
    assert "document.cookie" not in javascript


def test_frontend_avoids_unsafe_html_insertion():
    javascript = (
        APP_DIR / "static/js/auth.js"
    ).read_text(encoding="utf-8")

    assert ".innerHTML" not in javascript
    assert ".outerHTML" not in javascript
    assert "insertAdjacentHTML" not in javascript
    assert ".textContent" in javascript


def test_frontend_uses_csrf_header():
    javascript = (
        APP_DIR / "static/js/auth.js"
    ).read_text(encoding="utf-8")

    assert "X-CSRF-Token" in javascript
    assert 'apiRequest("/csrf")' in javascript


def test_frontend_uses_same_origin_credentials():
    javascript = (
        APP_DIR / "static/js/auth.js"
    ).read_text(encoding="utf-8")

    assert (
        'credentials: "same-origin"'
        in javascript
    )


def test_frontend_does_not_send_confirmation_password():
    javascript = (
        APP_DIR / "static/js/auth.js"
    ).read_text(encoding="utf-8")

    assert 'data.get("confirm_password")' in javascript
    assert "confirm_password:" not in javascript


def test_account_clears_private_information_on_pagehide():
    javascript = (
        APP_DIR / "static/js/auth.js"
    ).read_text(encoding="utf-8")

    assert '"pagehide"' in javascript

    assert 'element.textContent = ""' in javascript

    for identifier in (
        "account-display-name",
        "account-email",
        "account-status",
    ):
        assert identifier in javascript