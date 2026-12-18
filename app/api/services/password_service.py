"""Secure password hashing and verification."""

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


MIN_PASSWORD_LENGTH = 15
MAX_PASSWORD_LENGTH = 128


password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


class PasswordPolicyError(ValueError):
    """A password violates the application password policy."""


def validate_password(password: str) -> None:
    """Validate a password without modifying its contents."""

    if not isinstance(password, str):
        raise PasswordPolicyError(
            "Password must be a string"
        )

    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            "Password must contain at least 15 characters"
        )

    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            "Password must not exceed 128 characters"
        )


def hash_password(password: str) -> str:
    """Return an encoded Argon2id password hash."""

    validate_password(password)

    return password_hasher.hash(password)


def verify_password(
    password: str,
    encoded_hash: str,
) -> bool:
    """Verify credentials without exposing hash errors."""

    if not isinstance(password, str):
        return False

    if len(password) > MAX_PASSWORD_LENGTH:
        return False

    try:
        return password_hasher.verify(
            encoded_hash,
            password,
        )

    except (
        VerifyMismatchError,
        VerificationError,
        InvalidHashError,
    ):
        return False


def password_needs_rehash(
    encoded_hash: str,
) -> bool:
    """Determine whether a stored hash needs upgrading."""

    return password_hasher.check_needs_rehash(
        encoded_hash
    )