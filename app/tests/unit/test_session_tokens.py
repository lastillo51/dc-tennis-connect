"""Unit tests for authentication and CSRF tokens."""

from datetime import timedelta

from app.api.services.session_tokens import (
    SESSION_COOKIE_NAME,
    SESSION_LIFETIME,
    digest_session_token,
    generate_csrf_token,
    generate_session_token,
    verify_csrf_token,
)


def test_session_token_generated():
    token = generate_session_token()

    assert isinstance(token, str)
    assert len(token) >= 43


def test_session_tokens_are_unique():
    tokens = {
        generate_session_token()
        for _ in range(100)
    }

    assert len(tokens) == 100


def test_session_digest_has_expected_length():
    token = generate_session_token()

    digest = digest_session_token(token)

    assert len(digest) == 64
    assert digest != token

    assert all(
        char in "0123456789abcdef"
        for char in digest
    )


def test_session_digest_is_deterministic():
    token = generate_session_token()

    assert (
        digest_session_token(token)
        == digest_session_token(token)
    )


def test_different_tokens_have_different_digests():
    first = generate_session_token()
    second = generate_session_token()

    assert (
        digest_session_token(first)
        != digest_session_token(second)
    )


def test_csrf_token_generated():
    token = generate_csrf_token()

    assert len(token) >= 43


def test_csrf_tokens_are_independent():
    assert (
        generate_csrf_token()
        != generate_session_token()
    )


def test_matching_csrf_token_accepted():
    token = generate_csrf_token()

    assert verify_csrf_token(token, token)


def test_incorrect_csrf_token_rejected():
    token = generate_csrf_token()

    assert not verify_csrf_token(
        "incorrect-token",
        token,
    )


def test_empty_csrf_token_rejected():
    assert not verify_csrf_token("", "")


def test_oversized_csrf_token_rejected():
    assert not verify_csrf_token(
        "x" * 129,
        generate_csrf_token(),
    )


def test_unicode_csrf_input_rejected():
    assert not verify_csrf_token(
        "\u2603",
        generate_csrf_token(),
    )


def test_session_lifetime():
    assert SESSION_LIFETIME == timedelta(hours=24)


def test_session_cookie_name():
    assert SESSION_COOKIE_NAME == "dc_tennis_session"