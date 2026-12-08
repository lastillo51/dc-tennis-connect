"""Authentication configuration security tests."""

import pytest
from fastapi import Response

from app.api.services.auth_config import (
    clear_session_cookie,
    get_application_origin,
    session_cookie_secure,
    set_session_cookie,
)


@pytest.fixture(autouse=True)
def clean_auth_environment(monkeypatch):
    monkeypatch.delenv(
        "AUTH_ALLOW_LOCAL_HTTP",
        raising=False,
    )

    monkeypatch.delenv(
        "AUTH_APPLICATION_ORIGIN",
        raising=False,
    )


def test_http_rejected_by_default():
    with pytest.raises(
        RuntimeError,
        match="HTTPS required",
    ):
        get_application_origin()


def test_explicit_local_http_allowed(monkeypatch):
    monkeypatch.setenv(
        "AUTH_ALLOW_LOCAL_HTTP",
        "1",
    )

    assert (
        get_application_origin()
        == "http://127.0.0.1:8000"
    )

    assert not session_cookie_secure()


def test_https_cookie_is_secure(monkeypatch):
    monkeypatch.setenv(
        "AUTH_APPLICATION_ORIGIN",
        "https://tennis.example.test",
    )

    assert session_cookie_secure()


def test_local_flag_does_not_disable_https_cookie(
    monkeypatch,
):
    monkeypatch.setenv(
        "AUTH_ALLOW_LOCAL_HTTP",
        "1",
    )

    monkeypatch.setenv(
        "AUTH_APPLICATION_ORIGIN",
        "https://tennis.example.test",
    )

    assert session_cookie_secure()


@pytest.mark.parametrize(
    "origin",
    [
        "http://example.test",
        "http://192.0.2.10:8000",
        "http://127.0.0.1.example.test",
    ],
)
def test_remote_http_rejected(
    monkeypatch,
    origin,
):
    monkeypatch.setenv(
        "AUTH_ALLOW_LOCAL_HTTP",
        "1",
    )

    monkeypatch.setenv(
        "AUTH_APPLICATION_ORIGIN",
        origin,
    )

    with pytest.raises(RuntimeError):
        get_application_origin()


@pytest.mark.parametrize(
    "origin",
    [
        "https://example.test/path",
        "https://example.test?value=1",
        "https://user@example.test",
        "https://example.test#fragment",
    ],
)
def test_invalid_origin_rejected(
    monkeypatch,
    origin,
):
    monkeypatch.setenv(
        "AUTH_APPLICATION_ORIGIN",
        origin,
    )

    with pytest.raises(RuntimeError):
        get_application_origin()


def test_secure_cookie_attributes(monkeypatch):
    monkeypatch.setenv(
        "AUTH_APPLICATION_ORIGIN",
        "https://tennis.example.test",
    )

    response = Response()

    set_session_cookie(
        response,
        "fictional-session-token",
    )

    cookie = response.headers["set-cookie"].lower()

    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie
    assert "path=/" in cookie
    assert "max-age=86400" in cookie
    assert "domain=" not in cookie


def test_local_cookie_attributes(monkeypatch):
    monkeypatch.setenv(
        "AUTH_ALLOW_LOCAL_HTTP",
        "1",
    )

    response = Response()

    set_session_cookie(
        response,
        "fictional-session-token",
    )

    cookie = response.headers["set-cookie"].lower()

    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "secure" not in cookie


def test_cookie_removal(monkeypatch):
    monkeypatch.setenv(
        "AUTH_ALLOW_LOCAL_HTTP",
        "1",
    )

    response = Response()

    clear_session_cookie(response)

    cookie = response.headers["set-cookie"].lower()

    assert "max-age=0" in cookie
    assert "path=/" in cookie