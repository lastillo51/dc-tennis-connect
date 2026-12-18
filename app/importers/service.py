"""Transactional import service for approved DPR court records."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.court import Court, CourtSource
from app.importers.approvals import FacilityApproval
from app.importers.schemas import DPRCourtCandidate


SOURCE_NAME = "dcgis-dpr-parks"

SOURCE_URL = (
    "https://maps2.dcgis.dc.gov/dcgis/rest/services/"
    "DCGIS_DATA/Recreation_WebMercator/MapServer/9"
)


def import_approved_courts(
    db: Session,
    candidates: Sequence[DPRCourtCandidate],
    *,
    approvals: Sequence[FacilityApproval] | None = None,
    apply: bool = False,
) -> dict[str, int]:
    """Stage approved inserts; caller owns commit and rollback."""

    if not apply:
        raise ValueError(
            "Explicit apply=True is required for database writes"
        )

    if not db.in_transaction():
        raise ValueError(
            "An active database transaction is required"
        )

    if approvals is None:
        raise ValueError("Approval evidence is required")

    approval_by_id = {}

    for approval in approvals:
        identifier = approval.source_identifier

        if identifier in approval_by_id:
            raise ValueError("Duplicate approval identity")

        approval_by_id[identifier] = approval

    candidate_ids = [
        candidate.source_identifier
        for candidate in candidates
    ]

    if len(candidate_ids) != len(set(candidate_ids)):
        raise ValueError("Duplicate identity in import batch")

    if set(candidate_ids) != set(approval_by_id):
        raise ValueError(
            "Approval identities do not match import candidates"
        )

    # Validate the entire batch before writing.
    for candidate in candidates:
        if candidate.source_name != SOURCE_NAME:
            raise ValueError("Unexpected source namespace")

        if candidate.active is not True:
            raise ValueError("Facility activity is not verified")

        if candidate.public_access is not True:
            raise ValueError("Public access is not approved")

        approval = approval_by_id[candidate.source_identifier]

        if approval.public_access is not True:
            raise ValueError("Invalid public-access approval")

    inserted = 0
    unchanged = 0

    for candidate in candidates:
        approval = approval_by_id[candidate.source_identifier]

        existing_source = db.scalar(
            select(CourtSource).where(
                CourtSource.source_name == SOURCE_NAME,
                CourtSource.source_identifier
                == candidate.source_identifier,
            )
        )

        if existing_source is not None:
            existing_court = db.get(
                Court,
                existing_source.court_id,
            )

            if existing_court is None:
                raise ValueError(
                    "Existing source has no matching court"
                )

            if (
                existing_court.name != candidate.name
                or existing_court.address != candidate.address
                or existing_court.number_of_courts != candidate.number_of_courts
                or existing_court.public_access is not True
                or existing_court.reservation_required  != candidate.reservation_required
                or existing_court.latitude != candidate.latitude
                or existing_court.longitude != candidate.longitude


            ):
                raise ValueError(
                    "Existing court differs from approved source"
                )

            if (
                existing_source.approval_evidence_url
                != str(approval.evidence_url)
                or existing_source.approval_verified_at
                != approval.verified_at
            ):
                raise ValueError(
                    "Existing approval provenance differs"
                )

            unchanged += 1
            continue

        court = Court(
            name=candidate.name,
            address=candidate.address,
            latitude=candidate.latitude,
            longitude=candidate.longitude,
            number_of_courts=candidate.number_of_courts,
            public_access=True,
            availability_status="unknown",
            reservation_required=candidate.reservation_required,
        )

        source = CourtSource(
            source_name=SOURCE_NAME,
            source_identifier=candidate.source_identifier,
            source_url=SOURCE_URL,
            source_type="open_data",
            last_verified_at=None,
            approval_evidence_url=str(approval.evidence_url),
            approval_verified_at=approval.verified_at,
        )

        db.add(court)
        db.flush()

        source.court_id = court.id
        db.add(source)

        inserted += 1

    db.flush()

    return {
        "inserted": inserted,
        "unchanged": unchanged,
    }