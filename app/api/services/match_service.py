"""Transactional tennis match coordination services."""

from datetime import datetime, timezone

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas.match import (
    MatchBookingDetails,
    MatchListResponse,
    MatchParticipant,
    MatchRequestCreate,
    MatchResponse,
)
from app.api.services.match_lifecycle import (
    ACTIVE_STATUSES,
    MatchStatus,
    apply_lifecycle_transition,
    determine_lifecycle_status,
    require_aware_datetime,
)
from app.api.services.player_commitments import (
    has_booking_conflict,
    has_match_conflict,
)
from app.api.services.player_locks import (
    PlayerLockError,
    lock_players,
)
from app.db.models import (
    CommunityBooking,
    Court,
    CourtUnit,
    MatchRequest,
    Player,
    PlayerProfile,
)


class MatchError(Exception):
    """Base match coordination error."""


class MatchNotFound(MatchError):
    """Requested match resource is unavailable."""


class MatchForbidden(MatchError):
    """Operation is not authorized."""


class MatchConflict(MatchError):
    """Operation conflicts with match coordination rules."""


def require_transaction(db: Session) -> None:
    if not db.in_transaction():
        raise RuntimeError(
            "An active database transaction is required"
        )


def current_time(now=None):
    if now is None:
        now = datetime.now(timezone.utc)

    require_aware_datetime(now)

    return now


def lock_participants(
    db: Session,
    player_ids,
    *,
    actor_id: int,
    require_all_active: bool = True,
):
    """Lock participants and validate the acting player."""

    try:
        players = lock_players(
            db,
            player_ids,
            require_active=False,
        )

    except PlayerLockError as exc:
        raise MatchNotFound(
            "Player not found"
        ) from exc

    if not players[actor_id].is_active:
        raise MatchForbidden(
            "Active player account required"
        )

    if require_all_active and not all(
        player.is_active
        for player in players.values()
    ):
        raise MatchNotFound("Player not found")

    return players


def participant_condition(player_id):
    return or_(
        MatchRequest.sender_id == player_id,
        MatchRequest.recipient_id == player_id,
    )


def pair_condition(first_id, second_id):
    return or_(
        and_(
            MatchRequest.sender_id == first_id,
            MatchRequest.recipient_id == second_id,
        ),
        and_(
            MatchRequest.sender_id == second_id,
            MatchRequest.recipient_id == first_id,
        ),
    )


def get_booking(
    db: Session,
    booking_id: int,
    *,
    lock=False,
):
    statement = select(CommunityBooking).where(
        CommunityBooking.id == booking_id
    )

    if lock:
        statement = statement.with_for_update()

    statement = statement.execution_options(
        populate_existing=True
    )

    booking = db.scalar(statement)

    if booking is None:
        raise MatchNotFound("Booking not found")

    return booking


def get_associated_booking(
    db: Session,
    match: MatchRequest,
    *,
    lock=False,
):
    if match.booking_id is None:
        return None

    return get_booking(
        db,
        match.booking_id,
        lock=lock,
    )


def validate_owned_booking(
    db: Session,
    *,
    booking_id: int,
    sender_id: int,
    now: datetime,
):
    """Validate a sender-owned future confirmed booking."""

    owner_id = db.scalar(
        select(CommunityBooking.player_id).where(
            CommunityBooking.id == booking_id
        )
    )

    if owner_id is None:
        raise MatchNotFound("Booking not found")

    if owner_id != sender_id:
        raise MatchForbidden(
            "Booking belongs to another player"
        )

    booking = db.scalar(
        select(CommunityBooking)
        .where(
            CommunityBooking.id == booking_id,
            CommunityBooking.player_id == sender_id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if booking is None:
        raise MatchNotFound("Booking not found")

    if booking.status != "confirmed":
        raise MatchConflict(
            "Booking is not confirmed"
        )

    if booking.starts_at <= now:
        raise MatchConflict(
            "Booking has already started"
        )

    return booking


def validate_commitments(
    db: Session,
    *,
    sender_id: int,
    recipient_id: int,
    booking: CommunityBooking,
    exclude_match_id=None,
):
    """Validate both players' personal commitments."""

    for player_id in (sender_id, recipient_id):
        if has_booking_conflict(
            db,
            player_id=player_id,
            starts_at=booking.starts_at,
            ends_at=booking.ends_at,
            exclude_booking_id=booking.id,
        ):
            raise MatchConflict(
                "Player already has an overlapping booking"
            )

        if has_match_conflict(
            db,
            player_id=player_id,
            starts_at=booking.starts_at,
            ends_at=booking.ends_at,
            exclude_match_id=exclude_match_id,
        ):
            raise MatchConflict(
                "Player already has an overlapping accepted match"
            )


def flush_match(db: Session):
    """Translate expected database uniqueness violations."""

    try:
        db.flush()

    except IntegrityError as exc:
        constraint = getattr(
            getattr(exc.orig, "diag", None),
            "constraint_name",
            None,
        )

        if getattr(exc.orig, "sqlstate", None) == "23505":
            if constraint == "uq_match_requests_active_pair":
                raise MatchConflict(
                    "An active invitation already exists"
                ) from exc

            if constraint == "uq_match_requests_active_booking":
                raise MatchConflict(
                    "Booking already has an active invitation"
                ) from exc

        raise


def reconcile_active_matches(
    db: Session,
    *,
    condition,
    now: datetime,
):
    """Release stale active uniqueness restrictions.

    Caller must hold the relevant participant or booking
    owner locks before invoking this function.
    """

    matches = db.scalars(
        select(MatchRequest)
        .where(
            condition,
            MatchRequest.status.in_(ACTIVE_STATUSES),
        )
        .order_by(MatchRequest.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()

    for match in matches:
        booking = get_associated_booking(
            db,
            match,
            lock=True,
        )

        apply_lifecycle_transition(
            match,
            booking,
            now=now,
        )

    db.flush()


def ensure_pair_available(
    db: Session,
    *,
    sender_id: int,
    recipient_id: int,
    now: datetime,
):
    condition = pair_condition(
        sender_id,
        recipient_id,
    )

    reconcile_active_matches(
        db,
        condition=condition,
        now=now,
    )

    existing = db.scalar(
        select(MatchRequest.id)
        .where(
            condition,
            MatchRequest.status.in_(ACTIVE_STATUSES),
        )
        .limit(1)
    )

    if existing is not None:
        raise MatchConflict(
            "An active invitation already exists"
        )


def ensure_booking_available(
    db: Session,
    *,
    booking_id: int,
    now: datetime,
    exclude_match_id=None,
):
    condition = (
        MatchRequest.booking_id == booking_id
    )

    reconcile_active_matches(
        db,
        condition=condition,
        now=now,
    )

    statement = select(MatchRequest.id).where(
        condition,
        MatchRequest.status.in_(ACTIVE_STATUSES),
    )

    if exclude_match_id is not None:
        statement = statement.where(
            MatchRequest.id != exclude_match_id
        )

    if db.scalar(statement.limit(1)) is not None:
        raise MatchConflict(
            "Booking already has an active invitation"
        )


def to_match_response(
    db: Session,
    match: MatchRequest,
    *,
    now: datetime,
) -> MatchResponse:
    """Construct an explicitly allowlisted match response."""

    sender = db.get(Player, match.sender_id)
    recipient = db.get(Player, match.recipient_id)

    booking = get_associated_booking(db, match)

    effective_status = determine_lifecycle_status(
        match,
        booking,
        now=now,
    )

    booking_details = None

    if booking is not None:
        unit = db.get(
            CourtUnit,
            booking.court_unit_id,
        )

        court = db.get(
            Court,
            unit.court_id,
        )

        booking_details = MatchBookingDetails(
            booking_id=booking.id,
            court_id=court.id,
            court_name=court.name,
            court_unit_id=unit.id,
            unit_number=unit.unit_number,
            starts_at=booking.starts_at,
            ends_at=booking.ends_at,
            status=booking.status,
        )

    completed_at = match.completed_at
    expired_at = match.expired_at
    cancelled_at = match.cancelled_at

    # Read operations report effective lifecycle status
    # without writing to the database.
    if effective_status.value != match.status:
        if effective_status == MatchStatus.COMPLETED:
            completed_at = now

        elif effective_status == MatchStatus.EXPIRED:
            expired_at = now

        elif effective_status == MatchStatus.CANCELLED:
            cancelled_at = now

    return MatchResponse(
        id=match.id,
        sender=MatchParticipant(
            player_id=sender.id,
            display_name=sender.display_name,
        ),
        recipient=MatchParticipant(
            player_id=recipient.id,
            display_name=recipient.display_name,
        ),
        playing_preference=match.playing_preference,
        message=match.message,
        status=effective_status,
        booking=booking_details,
        created_at=match.created_at,
        updated_at=match.updated_at,
        responded_at=match.responded_at,
        cancelled_at=cancelled_at,
        completed_at=completed_at,
        expired_at=expired_at,
    )


def create_match(
    db: Session,
    *,
    player_id: int,
    data: MatchRequestCreate,
    now: datetime | None = None,
) -> MatchResponse:
    """Create a new invitation."""

    require_transaction(db)

    if player_id == data.recipient_id:
        raise MatchConflict(
            "Cannot invite yourself"
        )

    lock_participants(
        db,
        [player_id, data.recipient_id],
        actor_id=player_id,
    )

    now = current_time(now)

    profile = db.scalar(
        select(PlayerProfile)
        .where(
            PlayerProfile.player_id == data.recipient_id,
            PlayerProfile.discoverable.is_(True),
        )
        .execution_options(populate_existing=True)
    )

    if profile is None:
        raise MatchNotFound("Player not found")

    ensure_pair_available(
        db,
        sender_id=player_id,
        recipient_id=data.recipient_id,
        now=now,
    )

    if data.booking_id is not None:
        booking = validate_owned_booking(
            db,
            booking_id=data.booking_id,
            sender_id=player_id,
            now=now,
        )

        ensure_booking_available(
            db,
            booking_id=booking.id,
            now=now,
        )

    match = MatchRequest(
        sender_id=player_id,
        recipient_id=data.recipient_id,
        playing_preference=data.playing_preference.value,
        booking_id=data.booking_id,
        message=data.message,
        status="pending",
        created_at=now,
        updated_at=now,
    )

    db.add(match)
    flush_match(db)
    db.refresh(match)

    return to_match_response(
        db,
        match,
        now=now,
    )


def get_locked_match(
    db: Session,
    *,
    match_id: int,
    player_id: int,
    require_all_active=True,
):
    """Authorize the actor before locking match resources."""

    require_transaction(db)

    participants = db.execute(
        select(
            MatchRequest.sender_id,
            MatchRequest.recipient_id,
        ).where(
            MatchRequest.id == match_id,
            participant_condition(player_id),
        )
    ).one_or_none()

    if participants is None:
        raise MatchNotFound("Match not found")

    lock_participants(
        db,
        list(participants),
        actor_id=player_id,
        require_all_active=require_all_active,
    )

    match = db.scalar(
        select(MatchRequest)
        .where(
            MatchRequest.id == match_id,
            participant_condition(player_id),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if match is None:
        raise MatchNotFound("Match not found")

    return match


def get_effective_status(
    db: Session,
    match: MatchRequest,
    *,
    now: datetime,
):
    booking = get_associated_booking(
        db,
        match,
        lock=True,
    )

    return determine_lifecycle_status(
        match,
        booking,
        now=now,
    )


def accept_match(
    db: Session,
    *,
    player_id: int,
    match_id: int,
    now: datetime | None = None,
) -> MatchResponse:
    """Accept an invitation as its recipient."""

    match = get_locked_match(
        db,
        match_id=match_id,
        player_id=player_id,
    )

    if match.recipient_id != player_id:
        raise MatchForbidden(
            "Only the recipient can accept an invitation"
        )

    now = current_time(now)

    if get_effective_status(
        db,
        match,
        now=now,
    ) != MatchStatus.PENDING:
        raise MatchConflict(
            "Invitation is no longer pending"
        )

    if match.booking_id is not None:
        booking = validate_owned_booking(
            db,
            booking_id=match.booking_id,
            sender_id=match.sender_id,
            now=now,
        )

        validate_commitments(
            db,
            sender_id=match.sender_id,
            recipient_id=match.recipient_id,
            booking=booking,
            exclude_match_id=match.id,
        )

    match.status = "accepted"
    match.responded_at = now
    match.updated_at = now

    flush_match(db)

    return to_match_response(
        db,
        match,
        now=now,
    )


def decline_match(
    db: Session,
    *,
    player_id: int,
    match_id: int,
    now: datetime | None = None,
) -> MatchResponse:
    """Decline a pending invitation as its recipient."""

    match = get_locked_match(
        db,
        match_id=match_id,
        player_id=player_id,
        require_all_active=False,
    )

    if match.recipient_id != player_id:
        raise MatchForbidden(
            "Only the recipient can decline an invitation"
        )

    now = current_time(now)

    if get_effective_status(
        db,
        match,
        now=now,
    ) != MatchStatus.PENDING:
        raise MatchConflict(
            "Invitation is no longer pending"
        )

    match.status = "declined"
    match.responded_at = now
    match.updated_at = now

    flush_match(db)

    return to_match_response(
        db,
        match,
        now=now,
    )


def cancel_match(
    db: Session,
    *,
    player_id: int,
    match_id: int,
    now: datetime | None = None,
) -> MatchResponse:
    """Withdraw an invitation or cancel an accepted match."""

    match = get_locked_match(
        db,
        match_id=match_id,
        player_id=player_id,
        require_all_active=False,
    )

    now = current_time(now)

    status = get_effective_status(
        db,
        match,
        now=now,
    )

    if status == MatchStatus.PENDING:
        if match.sender_id != player_id:
            raise MatchForbidden(
                "Only the sender can withdraw an invitation"
            )

    elif status != MatchStatus.ACCEPTED:
        raise MatchConflict(
            "Match is no longer active"
        )

    match.status = "cancelled"
    match.cancelled_at = now
    match.updated_at = now

    flush_match(db)

    return to_match_response(
        db,
        match,
        now=now,
    )


def associate_booking(
    db: Session,
    *,
    player_id: int,
    match_id: int,
    booking_id: int,
    now: datetime | None = None,
) -> MatchResponse:
    """Associate an owned booking with an active invitation."""

    match = get_locked_match(
        db,
        match_id=match_id,
        player_id=player_id,
    )

    if match.sender_id != player_id:
        raise MatchForbidden(
            "Only the sender can associate a booking"
        )

    now = current_time(now)

    status = get_effective_status(
        db,
        match,
        now=now,
    )

    if status.value not in ACTIVE_STATUSES:
        raise MatchConflict(
            "Match is no longer active"
        )

    # Do not silently replace an agreed time or location.
    if (
        match.booking_id is not None
        and match.booking_id != booking_id
    ):
        raise MatchConflict(
            "Match already has an associated booking"
        )

    booking = validate_owned_booking(
        db,
        booking_id=booking_id,
        sender_id=player_id,
        now=now,
    )

    ensure_booking_available(
        db,
        booking_id=booking.id,
        now=now,
        exclude_match_id=match.id,
    )

    if status == MatchStatus.ACCEPTED:
        validate_commitments(
            db,
            sender_id=match.sender_id,
            recipient_id=match.recipient_id,
            booking=booking,
            exclude_match_id=match.id,
        )

    match.booking_id = booking.id
    match.updated_at = now

    flush_match(db)

    return to_match_response(
        db,
        match,
        now=now,
    )


def validate_reader(db: Session, player_id: int):
    player = db.scalar(
        select(Player).where(
            Player.id == player_id,
            Player.is_active.is_(True),
        )
    )

    if player is None:
        raise MatchForbidden(
            "Active player account required"
        )


def get_match(
    db: Session,
    *,
    player_id: int,
    match_id: int,
    now: datetime | None = None,
) -> MatchResponse:
    """Retrieve a match visible only to its participants."""

    validate_reader(db, player_id)

    match = db.scalar(
        select(MatchRequest).where(
            MatchRequest.id == match_id,
            participant_condition(player_id),
        )
    )

    if match is None:
        raise MatchNotFound("Match not found")

    return to_match_response(
        db,
        match,
        now=current_time(now),
    )


def list_matches(
    db: Session,
    *,
    player_id: int,
    direction: str = "all",
    limit: int = 20,
    offset: int = 0,
    now: datetime | None = None,
) -> MatchListResponse:
    """Retrieve a bounded page of personal match history."""

    validate_reader(db, player_id)

    if not 1 <= limit <= 50:
        raise ValueError("Invalid page size")

    if not 0 <= offset <= 10000:
        raise ValueError("Invalid page offset")

    if direction == "incoming":
        condition = (
            MatchRequest.recipient_id == player_id
        )

    elif direction == "outgoing":
        condition = (
            MatchRequest.sender_id == player_id
        )

    elif direction == "all":
        condition = participant_condition(player_id)

    else:
        raise ValueError("Invalid match direction")

    now = current_time(now)

    total = db.scalar(
        select(func.count())
        .select_from(MatchRequest)
        .where(condition)
    )

    matches = db.scalars(
        select(MatchRequest)
        .where(condition)
        .order_by(
            MatchRequest.created_at.desc(),
            MatchRequest.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    ).all()

    items = [
        to_match_response(db, match, now=now)
        for match in matches
    ]

    total = int(total or 0)

    return MatchListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(items) < total,
    )