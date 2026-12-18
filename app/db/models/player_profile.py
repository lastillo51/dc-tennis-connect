"""Persistent tennis preferences for registered players."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PlayerProfile(Base):
    """Optional tennis profile belonging to a player."""

    __tablename__ = "player_profiles"

    __table_args__ = (
        CheckConstraint(
            "skill_level IN "
            "('beginner', 'intermediate', 'advanced')",
            name="ck_player_profiles_skill_level",
        ),
        CheckConstraint(
            "playing_preference IN "
            "('singles', 'doubles', 'practice', 'any')",
            name="ck_player_profiles_preference",
        ),
    )

    player_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey(
            "players.id",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )

    skill_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    playing_preference: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    availability_description: Mapped[str | None] = (
        mapped_column(
            String(200),
            nullable=True,
        )
    )

    bio: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    discoverable: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )