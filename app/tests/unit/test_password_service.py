"""Unit tests for password security."""

import pytest

from app.api.services.password_service import (
    PasswordPolicyError,
    hash_password,
    password_needs_rehash,
    validate_password,
    verify_password,
)


TEST_PASSWORD = "fictional test passphrase 123"


@pytest.fixture(scope="module")
def encoded_password():
    return hash_password(TEST_PASSWORD)


def test_password_hash_uses_argon2id(
    encoded_password,
):
    assert encoded_password.startswith("$argon2id$")
    assert encoded_password != TEST_PASSWORD


def test_password_hash_fits_database_column(
    encoded_password,
):
    assert len(encoded_password) <= 255


def test_correct_password_verifies(
    encoded_password,
):
    assert verify_password(
        TEST_PASSWORD,
        encoded_password,
    )


def test_incorrect_password_rejected(
    encoded_password,
):
    assert not verify_password(
        "incorrect fictional password",
        encoded_password,
    )


def test_identical_passwords_have_different_hashes(
    encoded_password,
):
    second = hash_password(TEST_PASSWORD)

    assert second != encoded_password

    assert verify_password(
        TEST_PASSWORD,
        second,
    )


@pytest.mark.parametrize(
    "password",
    ["", "short", "x" * 14],
)
def test_short_password_rejected(password):
    with pytest.raises(
        PasswordPolicyError,
        match="at least 15",
    ):
        validate_password(password)


def test_minimum_password_length_accepted():
    validate_password("x" * 15)


def test_maximum_password_length_accepted():
    validate_password("x" * 128)


def test_oversized_password_rejected():
    with pytest.raises(
        PasswordPolicyError,
        match="must not exceed",
    ):
        validate_password("x" * 129)


def test_oversized_login_password_rejected(
    encoded_password,
):
    assert not verify_password(
        "x" * 129,
        encoded_password,
    )


@pytest.mark.parametrize(
    "invalid_hash",
    ["", "invalid-hash", "plaintext-password"],
)
def test_invalid_hash_rejected(invalid_hash):
    assert not verify_password(
        TEST_PASSWORD,
        invalid_hash,
    )


def test_password_whitespace_preserved():
    password = "  fictional password  "

    encoded = hash_password(password)

    assert verify_password(password, encoded)

    assert not verify_password(
        password.strip(),
        encoded,
    )


def test_unicode_password_supported():
    password = "fictional-password-\u00e9-\u2603"

    encoded = hash_password(password)

    assert verify_password(password, encoded)


def test_current_hash_does_not_require_rehash(
    encoded_password,
):
    assert not password_needs_rehash(
        encoded_password
    )