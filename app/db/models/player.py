"""Persistent player account model."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    String,
    UniqueConstraint,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Player(Base):
    """A registered DC Tennis Connect player."""

    __tablename__ = "players"

    __table_args__ = (
        UniqueConstraint(
            "email",
            name="uq_players_email",
        ),
        CheckConstraint(
            "email = lower(btrim(email)) "
            "AND char_length(email) > 0",
            name="ck_players_email_normalized",
        ),
        CheckConstraint(
            "char_length(btrim(display_name)) > 0",
            name="ck_players_display_name_not_blank",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    email: Mapped[str] = mapped_column(
        String(254),
        nullable=False,
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    display_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    bookings: Mapped[list["CommunityBooking"]] = relationship(
        back_populates="player",
        passive_deletes="all",
    )