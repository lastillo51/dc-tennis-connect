"""Authentication request and response schema tests."""

import pytest
from pydantic import ValidationError

from app.api.schemas.auth import (
    PlayerLogin,
    PlayerRegister,
    PlayerResponse,
)


def registration_data():
    return {
        "email": "fictional@example.test",
        "display_name": "Fictional Player",
        "password": "fictional test passphrase 123",
    }


def test_valid_registration():
    data = registration_data()

    player = PlayerRegister.model_validate(data)

    assert player.email == data["email"]
    assert player.display_name == data["display_name"]

    assert (
        player.password.get_secret_value()
        == data["password"]
    )


def test_registration_normalizes_email():
    data = registration_data()
    data["email"] = "  FICTIONAL@EXAMPLE.TEST  "

    player = PlayerRegister.model_validate(data)

    assert player.email == "fictional@example.test"


def test_display_name_is_trimmed():
    data = registration_data()
    data["display_name"] = "  Fictional Player  "

    player = PlayerRegister.model_validate(data)

    assert player.display_name == "Fictional Player"


@pytest.mark.parametrize(
    "email",
    [
        "",
        "invalid",
        "player@",
        "@example.test",
        "player @example.test",
    ],
)
def test_invalid_email_rejected(email):
    data = registration_data()
    data["email"] = email

    with pytest.raises(ValidationError):
        PlayerRegister.model_validate(data)


def test_blank_display_name_rejected():
    data = registration_data()
    data["display_name"] = "   "

    with pytest.raises(ValidationError):
        PlayerRegister.model_validate(data)


def test_short_registration_password_rejected():
    data = registration_data()
    data["password"] = "short"

    with pytest.raises(ValidationError):
        PlayerRegister.model_validate(data)


def test_oversized_registration_password_rejected():
    data = registration_data()
    data["password"] = "x" * 129

    with pytest.raises(ValidationError):
        PlayerRegister.model_validate(data)


@pytest.mark.parametrize(
    "field, value",
    [
        ("id", 100),
        ("is_active", True),
        ("password_hash", "unauthorized-value"),
    ],
)
def test_unauthorized_registration_fields_rejected(
    field,
    value,
):
    data = registration_data()
    data[field] = value

    with pytest.raises(ValidationError):
        PlayerRegister.model_validate(data)


def test_password_hidden_from_representation():
    data = registration_data()

    player = PlayerRegister.model_validate(data)

    assert data["password"] not in repr(player)
    assert data["password"] not in str(player)


def test_login_normalizes_email():
    login = PlayerLogin(
        email="  FICTIONAL@EXAMPLE.TEST  ",
        password="fictional test passphrase 123",
    )

    assert login.email == "fictional@example.test"


@pytest.mark.parametrize(
    "password",
    ["", "x" * 129],
)
def test_invalid_login_password_rejected(password):
    with pytest.raises(ValidationError):
        PlayerLogin(
            email="fictional@example.test",
            password=password,
        )


def test_login_rejects_player_id():
    with pytest.raises(ValidationError):
        PlayerLogin(
            email="fictional@example.test",
            password="fictional test passphrase 123",
            player_id=100,
        )


def test_player_response_excludes_password():
    player = PlayerResponse.model_validate({
        "id": 1,
        "email": "fictional@example.test",
        "display_name": "Fictional Player",
        "is_active": True,
        "password_hash": "fictional-hash",
    })

    assert set(player.model_dump()) == {
        "id",
        "email",
        "display_name",
        "is_active",
    }