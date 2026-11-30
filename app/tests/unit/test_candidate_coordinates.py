"""Unit tests for DPR candidate coordinate validation."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.importers.schemas import DPRCourtCandidate


def make_candidate(**overrides):
    data = {
        "source_identifier": "DPR_999999999",
        "global_id": uuid4(),
        "object_id": 1,
        "name": "Fictional Tennis Facility",
        "address": "Example Address, Washington, DC",
        "number_of_courts": 2,
        "active": True,
    }

    data.update(overrides)
    return DPRCourtCandidate.model_validate(data)


def test_missing_coordinates_are_allowed():
    candidate = make_candidate()

    assert candidate.latitude is None
    assert candidate.longitude is None


def test_valid_coordinates_are_accepted():
    candidate = make_candidate(
        latitude=38.87008449963154,
        longitude=-76.9450328599048,
    )

    assert candidate.latitude == 38.87008449963154
    assert candidate.longitude == -76.9450328599048


@pytest.mark.parametrize(
    ("latitude", "longitude"),
    [
        (91, -77),
        (-91, -77),
        (38, 181),
        (38, -181),
        (float("nan"), -77),
        (38, float("inf")),
    ],
)
def test_invalid_coordinates_are_rejected(
    latitude,
    longitude,
):
    with pytest.raises(ValidationError):
        make_candidate(
            latitude=latitude,
            longitude=longitude,
        )


@pytest.mark.parametrize(
    "coordinates",
    [
        {"latitude": 38.9},
        {"longitude": -77.0},
    ],
)
def test_partial_coordinate_pair_is_rejected(coordinates):
    with pytest.raises(
        ValidationError,
        match="provided together",
    ):
        make_candidate(**coordinates)