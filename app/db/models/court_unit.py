"""Individual logical tennis court units."""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    UniqueConstraint,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class CourtUnit(Base):
    """An individually schedulable court within a facility."""

    __tablename__ = "court_units"

    __table_args__ = (
        UniqueConstraint(
            "court_id",
            "unit_number",
            name="uq_court_units_facility_number",
        ),
        CheckConstraint(
            "unit_number >= 1",
            name="ck_court_units_number_positive",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    court_id: Mapped[int] = mapped_column(
        ForeignKey(
            "courts.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    unit_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    court: Mapped["Court"] = relationship(
        back_populates="units",
    )

    bookings: Mapped[list["CommunityBooking"]] = relationship(
        back_populates="court_unit",
        passive_deletes="all",
    )