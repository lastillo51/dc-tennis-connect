"""Transactional community scheduling services."""

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas.scheduling import (
    BookingResponse,
    CourtUnitResponse,
    DailyCourtSchedule,
    FacilityScheduleResponse,
    PublicBookingResponse,
)
from app.api.services.scheduling_policy import (
    BOOKING_DURATION,
    MAX_ADVANCE_DAYS,
    MAX_FUTURE_BOOKINGS,
    generate_daily_slots,
    get_daily_schedule_bounds,
    validate_booking_start,
)
from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    Player,
)

from app.api.services.player_locks import (
    PlayerLockError,
    lock_players,
)

from app.api.services.player_commitments import (
    has_match_conflict,
)

from app.api.services.match_lifecycle import (
    ACTIVE_STATUSES,
    apply_lifecycle_transition,
)

from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    MatchRequest,
    Player,
)

class SchedulingError(Exception):
    """Base scheduling service error."""


class SchedulingNotFound(SchedulingError):
    """Requested scheduling resource does not exist."""


class SchedulingForbidden(SchedulingError):
    """Player is not authorized to perform the operation."""


class SchedulingConflict(SchedulingError):
    """Booking conflicts with existing scheduling rules."""


def require_transaction(db: Session) -> None:
    """Require the caller to manage a transaction."""

    if not db.in_transaction():
        raise RuntimeError(
            "An active database transaction is required"
        )


def lock_player(
    db: Session,
    player_id: int,
) -> Player:
    """Serialize scheduling changes for an individual player."""

    try:
        players = lock_players(
            db,
            [player_id],
        )

    except PlayerLockError as exc:
        raise SchedulingForbidden(
            "Active player account required"
        ) from exc

    return players[player_id]


def list_court_units(
    db: Session,
    court_id: int,
) -> list[CourtUnitResponse]:
    """Retrieve logical units for an existing facility."""

    court = db.get(Court, court_id)

    if court is None:
        raise SchedulingNotFound("Court not found")

    units = db.scalars(
        select(CourtUnit)
        .where(CourtUnit.court_id == court_id)
        .order_by(CourtUnit.unit_number)
    ).all()

    return [
        CourtUnitResponse(
            id=unit.id,
            court_id=unit.court_id,
            unit_number=unit.unit_number,
            enabled=(
                unit.enabled
                and court.availability_status != "closed"
            ),
        )
        for unit in units
    ]


def get_facility_schedule(
    db: Session,
    court_id: int,
    schedule_date: date,
    *,
    now: datetime | None = None,
) -> FacilityScheduleResponse:
    """Retrieve public community scheduling information."""

    if now is None:
        now = datetime.now(timezone.utc)

    court = db.get(Court, court_id)

    if court is None:
        raise SchedulingNotFound("Court not found")

    opening, closing = get_daily_schedule_bounds(
        schedule_date
    )

    units = list_court_units(db, court_id)

    unit_ids = [unit.id for unit in units]

    bookings = db.scalars(
        select(CommunityBooking)
        .where(
            CommunityBooking.court_unit_id.in_(unit_ids),
            CommunityBooking.status == "confirmed",
            CommunityBooking.starts_at < closing,
            CommunityBooking.ends_at > opening,
        )
        .order_by(CommunityBooking.starts_at)
    ).all()

    slots = generate_daily_slots(schedule_date)

    schedules = []

    for unit in units:
        unit_bookings = [
            booking
            for booking in bookings
            if booking.court_unit_id == unit.id
        ]

        available = []

        if unit.enabled:
            for start in slots:
                end = start + BOOKING_DURATION

                if start <= now:
                    continue

                if start > (
                    now + timedelta(days=MAX_ADVANCE_DAYS)
                ):
                    continue

                overlaps = any(
                    booking.starts_at < end
                    and booking.ends_at > start
                    for booking in unit_bookings
                )

                if not overlaps:
                    available.append(start)

        schedules.append(
            DailyCourtSchedule(
                court_unit_id=unit.id,
                unit_number=unit.unit_number,
                enabled=unit.enabled,
                bookings=[
                    PublicBookingResponse.model_validate(
                        booking
                    )
                    for booking in unit_bookings
                ],
                available_starts=available,
            )
        )

    return FacilityScheduleResponse(
        court_id=court_id,
        schedule_date=schedule_date,
        units=schedules,
    )



def create_booking(
    db: Session,
    *,
    player_id: int,
    court_unit_id: int,
    starts_at: datetime,
    now: datetime | None = None,
) -> BookingResponse:
    """Create a validated community booking."""

    require_transaction(db)

    # Serialize booking operations for this player.
    lock_player(db, player_id)

    # Resolve the facility before acquiring court locks.
    court_id = db.scalar(
        select(CourtUnit.court_id).where(
            CourtUnit.id == court_unit_id
        )
    )

    if court_id is None:
        raise SchedulingNotFound("Court unit not found")

    # Acquire facility locks before individual unit locks.
    court = db.scalar(
        select(Court)
        .where(Court.id == court_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if court is None:
        raise SchedulingNotFound("Court not found")

    unit = db.scalar(
        select(CourtUnit)
        .where(
            CourtUnit.id == court_unit_id,
            CourtUnit.court_id == court.id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if unit is None:
        raise SchedulingNotFound("Court unit not found")

    if not unit.enabled:
        raise SchedulingConflict("Court unit is disabled")

    if court.availability_status == "closed":
        raise SchedulingConflict("Facility is closed")

    # Evaluate the current time after acquiring locks.
    if now is None:
        now = datetime.now(timezone.utc)

    start, end = validate_booking_start(
        starts_at,
        now=now,
    )

    # Count the player's confirmed future bookings.
    future_count = db.scalar(
        select(func.count())
        .select_from(CommunityBooking)
        .where(
            CommunityBooking.player_id == player_id,
            CommunityBooking.status == "confirmed",
            CommunityBooking.starts_at > now,
        )
    )

    if future_count >= MAX_FUTURE_BOOKINGS:
        raise SchedulingConflict(
            "Maximum future booking limit reached"
        )

    if has_match_conflict(
        db,
        player_id=player_id,
        starts_at=start,
        ends_at=end,
    ):
        raise SchedulingConflict(
            "Player already has an overlapping accepted match"
        )

    # Prevent overlapping bookings for the same player,
    # including bookings on different court units.
    personal_conflict = db.scalar(
        select(CommunityBooking.id)
        .where(
            CommunityBooking.player_id == player_id,
            CommunityBooking.status == "confirmed",
            CommunityBooking.starts_at < end,
            CommunityBooking.ends_at > start,
        )
        .limit(1)
    )

    if personal_conflict is not None:
        raise SchedulingConflict(
            "Player already has an overlapping booking"
        )

    # Prevent overlapping bookings on the same court unit.
    court_conflict = db.scalar(
        select(CommunityBooking.id)
        .where(
            CommunityBooking.court_unit_id == court_unit_id,
            CommunityBooking.status == "confirmed",
            CommunityBooking.starts_at < end,
            CommunityBooking.ends_at > start,
        )
        .limit(1)
    )

    if court_conflict is not None:
        raise SchedulingConflict(
            "Court unit already has an overlapping booking"
        )

    booking = CommunityBooking(
        player_id=player_id,
        court_unit_id=court_unit_id,
        starts_at=start,
        ends_at=end,
        status="confirmed",
    )

    # PostgreSQL provides the final safeguard against
    # overlapping bookings on the same court unit.
    try:
        with db.begin_nested():
            db.add(booking)
            db.flush()

    except IntegrityError as exc:
        if (
            getattr(exc.orig, "sqlstate", None) == "23P01"
            and getattr(
                getattr(exc.orig, "diag", None),
                "constraint_name",
                None,
            ) == "ex_bookings_no_court_overlap"
        ):
            raise SchedulingConflict(
                "Court unit already has an overlapping booking"
            ) from exc

        raise

    db.refresh(booking)

    return BookingResponse.model_validate(booking)


def list_player_bookings(
    db: Session,
    *,
    player_id: int,
) -> list[BookingResponse]:
    """Retrieve only the specified player's bookings."""

    player = db.get(Player, player_id)

    if player is None or not player.is_active:
        raise SchedulingForbidden(
            "Active player account required"
        )

    bookings = db.scalars(
        select(CommunityBooking)
        .where(
            CommunityBooking.player_id == player_id
        )
        .order_by(
            CommunityBooking.starts_at.desc(),
            CommunityBooking.id.desc(),
        )
    ).all()

    return [
        BookingResponse.model_validate(booking)
        for booking in bookings
    ]


def cancel_booking(
    db: Session,
    *,
    player_id: int,
    booking_id: int,
    now: datetime | None = None,
) -> BookingResponse:
    """Cancel an owned booking and associated active matches."""

    require_transaction(db)

    # Every match mutation involving this booking
    # also locks its owner.
    lock_player(db, player_id)

    # Check ownership before acquiring the booking lock.
    owner_id = db.scalar(
        select(CommunityBooking.player_id).where(
            CommunityBooking.id == booking_id
        )
    )

    if owner_id is None:
        raise SchedulingNotFound("Booking not found")

    if owner_id != player_id:
        raise SchedulingForbidden(
            "Booking belongs to another player"
        )

    booking = db.scalar(
        select(CommunityBooking)
        .where(
            CommunityBooking.id == booking_id,
            CommunityBooking.player_id == player_id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if booking is None:
        raise SchedulingNotFound("Booking not found")

    if booking.status == "cancelled":
        return BookingResponse.model_validate(booking)

    if now is None:
        now = datetime.now(timezone.utc)

    if booking.starts_at <= now:
        raise SchedulingConflict(
            "Booking has already started"
        )

    matches = db.scalars(
        select(MatchRequest)
        .where(
            MatchRequest.booking_id == booking.id,
            MatchRequest.status.in_(ACTIVE_STATUSES),
        )
        .order_by(MatchRequest.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()

    # Recognize invitations that had already expired
    # before the booking was cancelled.
    for match in matches:
        apply_lifecycle_transition(
            match,
            booking,
            now=now,
        )

    booking.status = "cancelled"
    booking.cancelled_at = now

    # Cancel remaining active invitations atomically.
    for match in matches:
        apply_lifecycle_transition(
            match,
            booking,
            now=now,
        )

    db.flush()
    db.refresh(booking)

    return BookingResponse.model_validate(booking)