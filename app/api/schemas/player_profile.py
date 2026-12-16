"""API schemas for tennis profiles and player discovery."""

from datetime import datetime
from enum import StrEnum

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class SkillLevel(StrEnum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class PlayingPreference(StrEnum):
    SINGLES = "singles"
    DOUBLES = "doubles"
    PRACTICE = "practice"
    ANY = "any"


class PlayerProfileUpdate(BaseModel):
    """Fields a player may create or update."""

    model_config = ConfigDict(extra="forbid")

    skill_level: SkillLevel
    playing_preference: PlayingPreference

    availability_description: str | None = Field(
        default=None,
        max_length=200,
    )

    bio: str | None = Field(
        default=None,
        max_length=500,
    )

    discoverable: bool = Field(
        default=False,
        strict=True,
    )

    @field_validator(
        "availability_description",
        "bio",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(cls, value):
        if isinstance(value, str):
            return value.strip() or None

        return value


class PublicPlayerProfile(BaseModel):
    """Information available to other registered players."""

    player_id: int
    display_name: str
    skill_level: SkillLevel
    playing_preference: PlayingPreference
    availability_description: str | None
    bio: str | None


class PlayerProfileResponse(PublicPlayerProfile):
    """Complete profile visible to its owner."""

    discoverable: bool
    created_at: datetime
    updated_at: datetime


class PlayerDiscoveryResponse(BaseModel):
    """Paginated player discovery results."""

    items: list[PublicPlayerProfile]

    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=50)
    offset: int = Field(ge=0, le=10000)

    has_more: bool