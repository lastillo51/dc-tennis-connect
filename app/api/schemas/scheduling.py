"""Pydantic schemas for community scheduling."""

from datetime import date, datetime
from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
)


BookingStatus = Literal["confirmed", "cancelled"]


class BookingCreate(BaseModel):
    """Client request to create a community booking."""

    model_config = ConfigDict(extra="forbid")

    court_unit_id: int = Field(
        gt=0,
        strict=True,
    )

    starts_at: AwareDatetime


class CourtUnitResponse(BaseModel):
    """Public information about a logical court unit."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    court_id: int
    unit_number: int
    enabled: bool


class BookingResponse(BaseModel):
    """Booking information visible to its owner."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    court_unit_id: int
    starts_at: datetime
    ends_at: datetime
    status: BookingStatus
    created_at: datetime
    cancelled_at: datetime | None = None


class PublicBookingResponse(BaseModel):
    """Public schedule entry without player information."""

    model_config = ConfigDict(from_attributes=True)

    court_unit_id: int
    starts_at: datetime
    ends_at: datetime


class DailyCourtSchedule(BaseModel):
    """Community schedule for an individual court."""

    court_unit_id: int
    unit_number: int
    enabled: bool

    bookings: list[PublicBookingResponse]

    available_starts: list[datetime]


class FacilityScheduleResponse(BaseModel):
    """Daily community schedule for a tennis facility."""

    court_id: int
    schedule_date: date

    timezone: str = "America/New_York"

    opening_time: str = "05:00"
    closing_time: str = "20:00"

    booking_duration_minutes: int = 60
    booking_interval_minutes: int = 30

    units: list[DailyCourtSchedule]

    disclaimer: str = (
        "Community bookings are voluntary and do not "
        "constitute official court reservations or "
        "guarantee physical court availability."
    )