"""Request and response schemas for player authentication."""

import re

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
)

from app.api.services.password_service import (
    MAX_PASSWORD_LENGTH,
    validate_password,
)


EMAIL_PATTERN = re.compile(
    r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
)


def normalize_email(value: str) -> str:
    """Normalize and validate an account email address."""

    normalized = value.strip().lower()

    if not 3 <= len(normalized) <= 254:
        raise ValueError("Invalid email address")

    if EMAIL_PATTERN.fullmatch(normalized) is None:
        raise ValueError("Invalid email address")

    return normalized


class PlayerRegister(BaseModel):
    """Registration request for a new player."""

    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
    )

    email: str = Field(max_length=254)

    display_name: str = Field(
        min_length=1,
        max_length=100,
    )

    password: SecretStr

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("display_name")
    @classmethod
    def validate_display_name(
        cls,
        value: str,
    ) -> str:
        value = value.strip()

        if not value:
            raise ValueError(
                "Display name cannot be blank"
            )

        return value

    @field_validator("password")
    @classmethod
    def validate_registration_password(
        cls,
        value: SecretStr,
    ) -> SecretStr:
        validate_password(
            value.get_secret_value()
        )

        return value


class PlayerLogin(BaseModel):
    """Login request for an existing player."""

    model_config = ConfigDict(
        extra="forbid",
        hide_input_in_errors=True,
    )

    email: str = Field(max_length=254)
    password: SecretStr

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("password")
    @classmethod
    def validate_login_password(
        cls,
        value: SecretStr,
    ) -> SecretStr:
        password = value.get_secret_value()

        if not 1 <= len(password) <= MAX_PASSWORD_LENGTH:
            raise ValueError("Invalid credentials")

        return value


class PlayerResponse(BaseModel):
    """Private account information for its authenticated owner."""

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int
    email: str
    display_name: str
    is_active: bool