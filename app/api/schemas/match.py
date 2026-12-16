"""API schemas for tennis match coordination."""

from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from app.api.schemas.player_profile import PlayingPreference
from app.api.services.match_lifecycle import MatchStatus


class MatchRequestCreate(BaseModel):
    """Create an invitation as the authenticated player."""

    model_config = ConfigDict(extra="forbid")

    recipient_id: int = Field(
        gt=0,
        le=2147483647,
        strict=True,
    )

    playing_preference: PlayingPreference

    booking_id: int | None = Field(
        default=None,
        gt=0,
        le=2147483647,
        strict=True,
    )

    message: str | None = Field(
        default=None,
        max_length=500,
    )

    @field_validator("message", mode="before")
    @classmethod
    def normalize_message(cls, value):
        if isinstance(value, str):
            return value.strip() or None

        return value


class MatchBookingUpdate(BaseModel):
    """Associate an existing community booking."""

    model_config = ConfigDict(extra="forbid")

    booking_id: int = Field(
        gt=0,
        le=2147483647,
        strict=True,
    )


class MatchParticipant(BaseModel):
    """Minimal participant information."""

    player_id: int
    display_name: str


class MatchBookingDetails(BaseModel):
    """Booking information shared with match participants."""

    booking_id: int
    court_id: int
    court_name: str
    court_unit_id: int
    unit_number: int

    starts_at: datetime
    ends_at: datetime

    status: str


class MatchResponse(BaseModel):
    """Match information visible only to its participants."""

    id: int

    sender: MatchParticipant
    recipient: MatchParticipant

    playing_preference: PlayingPreference
    message: str | None

    status: MatchStatus

    booking: MatchBookingDetails | None

    created_at: datetime
    updated_at: datetime

    responded_at: datetime | None
    cancelled_at: datetime | None
    completed_at: datetime | None
    expired_at: datetime | None


class MatchListResponse(BaseModel):
    """Bounded match dashboard results."""

    items: list[MatchResponse]

    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=50)
    offset: int = Field(ge=0, le=10000)

    has_more: bool