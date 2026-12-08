"""Persistent authentication sessions for registered players."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PlayerSession(Base):
    """Server-side authentication session."""

    __tablename__ = "player_sessions"

    __table_args__ = (
        UniqueConstraint(
            "token_digest",
            name="uq_player_sessions_token_digest",
        ),
        CheckConstraint(
            "char_length(token_digest) = 64",
            name="ck_player_sessions_digest_length",
        ),
        CheckConstraint(
            "expires_at > created_at",
            name="ck_player_sessions_expiration",
        ),
        CheckConstraint(
            "revoked_at IS NULL "
            "OR revoked_at >= created_at",
            name="ck_player_sessions_revocation",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    player_id: Mapped[int] = mapped_column(
        ForeignKey(
            "players.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    token_digest: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    csrf_token: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )