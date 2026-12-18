"""Integration tests for the DPR court import service."""

import os
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db.models.court import Court, CourtSource
from app.importers.approvals import FacilityApproval
from app.importers.schemas import DPRCourtCandidate
from app.importers.service import (
    SOURCE_NAME,
    SOURCE_URL,
    import_approved_courts,
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL integration tests",
)


# ---------------------------------------------------------
# Fictional test-data factories
# ---------------------------------------------------------

def make_candidate() -> DPRCourtCandidate:
    """Build a fictional, approved court candidate."""

    return DPRCourtCandidate(
        source_identifier=f"DPR_{uuid4().int}",
        global_id=uuid4(),
        object_id=1,
        name="Fictional Import Test Court",
        address="Example Address, Washington, DC",
        number_of_courts=2,
        active=True,
        public_access=True,
        reservation_required=None,
    )

def make_approval(candidate: DPRCourtCandidate) -> FacilityApproval:
    """Create validated fictional approval evidence."""

    return FacilityApproval(
        source_identifier=candidate.source_identifier,
        public_access=True,
        evidence_url="https://example.org/test-evidence",
        verified_at=datetime(
            2026,
            11,
            21,
            12,
            0,
            tzinfo=timezone.utc,
        ),
    )

# ---------------------------------------------------------
# Import authorization tests
# ---------------------------------------------------------

def test_import_requires_explicit_apply(db_session):
    """Database writes require apply=True."""

    candidate = make_candidate()

    with pytest.raises(ValueError, match="apply=True"):
        import_approved_courts(
            db_session,
            [candidate],
            approvals=[make_approval(candidate)],
        )


def test_import_requires_approval_evidence(db_session):
    """An import cannot proceed without approval evidence."""

    candidate = make_candidate()

    with db_session.begin():
        with pytest.raises(
            ValueError,
            match="Approval evidence is required",
        ):
            import_approved_courts(
                db_session,
                [candidate],
                apply=True,
            )


def test_unapproved_candidate_is_rejected(db_session):
    """Unapproved public access must block import."""

    candidate = make_candidate().model_copy(
        update={"public_access": None}
    )

    approval = make_approval(candidate)

    with db_session.begin():
        with pytest.raises(ValueError, match="Public access"):
            import_approved_courts(
                db_session,
                [candidate],
                approvals=[approval],
                apply=True,
            )


def test_duplicate_input_batch_is_rejected(db_session):
    """Duplicate source identities must be rejected."""

    candidate = make_candidate()

    with db_session.begin():
        with pytest.raises(
            ValueError,
            match="Duplicate identity",
        ):
            import_approved_courts(
                db_session,
                [candidate, candidate],
                approvals=[make_approval(candidate)],
                apply=True,
            )


# ---------------------------------------------------------
# Provenance persistence tests
# ---------------------------------------------------------

def test_import_persists_approval_provenance(db_session):
    """Store evidence URL and verification timestamp."""

    candidate = make_candidate()
    approval = make_approval(candidate)

    with db_session.begin():
        result = import_approved_courts(
            db_session,
            [candidate],
            approvals=[approval],
            apply=True,
        )

        assert result == {
            "inserted": 1,
            "unchanged": 0,
        }

        source = db_session.scalar(
            select(CourtSource).where(
                CourtSource.source_name == SOURCE_NAME,
                CourtSource.source_identifier
                == candidate.source_identifier,
            )
        )

        assert source is not None
        assert source.source_url == SOURCE_URL
        assert source.source_type == "open_data"

        assert source.approval_evidence_url == str(
            approval.evidence_url
        )

        assert (
            source.approval_verified_at
            == approval.verified_at
        )


def test_import_preserves_unknown_reservation_policy(db_session):
    """Unknown official reservation policy remains NULL."""

    candidate = make_candidate()
    approval = make_approval(candidate)

    with db_session.begin():
        result = import_approved_courts(
            db_session,
            [candidate],
            approvals=[approval],
            apply=True,
        )

        assert result["inserted"] == 1

        court = db_session.scalar(
            select(Court)
            .join(
                CourtSource,
                CourtSource.court_id == Court.id,
            )
            .where(
                CourtSource.source_name == SOURCE_NAME,
                CourtSource.source_identifier
                == candidate.source_identifier,
            )
        )

        assert court is not None
        assert court.reservation_required is None


# ---------------------------------------------------------
# Idempotency and conflict tests
# ---------------------------------------------------------

def test_repeated_import_does_not_duplicate(db_session):
    """Repeated imports must not duplicate source records."""

    candidate = make_candidate()
    approval = make_approval(candidate)

    with db_session.begin():
        first = import_approved_courts(
            db_session,
            [candidate],
            approvals=[approval],
            apply=True,
        )

        second = import_approved_courts(
            db_session,
            [candidate],
            approvals=[approval],
            apply=True,
        )

        assert first == {
            "inserted": 1,
            "unchanged": 0,
        }

        assert second == {
            "inserted": 0,
            "unchanged": 1,
        }

        sources = db_session.scalars(
            select(CourtSource).where(
                CourtSource.source_name == SOURCE_NAME,
                CourtSource.source_identifier
                == candidate.source_identifier,
            )
        ).all()

        assert len(sources) == 1


def test_changed_existing_court_requires_review(db_session):
    """Changed court information must not be overwritten."""

    candidate = make_candidate()
    approval = make_approval(candidate)

    with db_session.begin():
        import_approved_courts(
            db_session,
            [candidate],
            approvals=[approval],
            apply=True,
        )

        changed_candidate = candidate.model_copy(
            update={"name": "Changed Fictional Court"}
        )

        with pytest.raises(
            ValueError,
            match="Existing court differs",
        ):
            import_approved_courts(
                db_session,
                [changed_candidate],
                approvals=[approval],
                apply=True,
            )


# ---------------------------------------------------------
# Rollback and atomicity tests
# ---------------------------------------------------------

def test_failed_batch_does_not_persist_records(db_session):
    """Invalid batches must not insert partial records."""

    first = make_candidate()

    second = make_candidate().model_copy(
        update={
            "source_identifier": first.source_identifier,
        }
    )

    with db_session.begin():
        with pytest.raises(
            ValueError,
            match="Duplicate identity",
        ):
            import_approved_courts(
                db_session,
                [first, second],
                approvals=[make_approval(first)],
                apply=True,
            )

        sources = db_session.scalars(
            select(CourtSource).where(
                CourtSource.source_name == SOURCE_NAME,
                CourtSource.source_identifier
                == first.source_identifier,
            )
        ).all()

        assert sources == []


def test_import_rolls_back_after_database_failure(
    db_session,
    monkeypatch,
):
    """A database failure must roll back partial writes."""

    from app.importers import service

    candidate = make_candidate()
    approval = make_approval(candidate)

    original_flush = db_session.flush
    flush_count = 0

    def failing_flush(*args, **kwargs):
        nonlocal flush_count

        flush_count += 1

        if flush_count == 2:
            raise RuntimeError(
                "Simulated database failure"
            )

        return original_flush(*args, **kwargs)

    monkeypatch.setattr(
        db_session,
        "flush",
        failing_flush,
    )

    try:
        with pytest.raises(
            RuntimeError,
            match="Simulated database failure",
        ):
            with db_session.begin():
                service.import_approved_courts(
                    db_session,
                    [candidate],
                    approvals=[approval],
                    apply=True,
                )
    finally:
        monkeypatch.setattr(
            db_session,
            "flush",
            original_flush,
        )

    sources = db_session.scalars(
        select(CourtSource).where(
            CourtSource.source_name == SOURCE_NAME,
            CourtSource.source_identifier
            == candidate.source_identifier,
        )
    ).all()

    assert sources == []


def test_failed_import_does_not_persist_court(db_session):
    """Failed import must not leave an orphaned court."""

    candidate = make_candidate()
    approval = make_approval(candidate)

    with pytest.raises(RuntimeError):
        with db_session.begin():
            import_approved_courts(
                db_session,
                [candidate],
                approvals=[approval],
                apply=True,
            )

            raise RuntimeError("Simulated transaction failure")

    courts = db_session.scalars(
        select(Court).where(
            Court.name == candidate.name,
            Court.address == candidate.address,
        )
    ).all()

    assert courts == []

def test_changed_reservation_policy_requires_review(db_session):
    candidate = make_candidate()
    approval = make_approval(candidate)

    with db_session.begin():
        import_approved_courts(
            db_session,
            [candidate],
            approvals=[approval],
            apply=True,
        )

        changed = candidate.model_copy(
            update={"reservation_required": False}
        )

        with pytest.raises(
            ValueError,
            match="Existing court differs",
        ):
            import_approved_courts(
                db_session,
                [changed],
                approvals=[approval],
                apply=True,
            )

def test_database_rejects_duplicate_source_identity(db_session):
    """Database constraint rejects duplicate source identities."""

    from sqlalchemy.exc import IntegrityError

    candidate = make_candidate()
    approval = make_approval(candidate)

    with pytest.raises(IntegrityError):
        with db_session.begin():
            import_approved_courts(
                db_session,
                [candidate],
                approvals=[approval],
                apply=True,
            )

            duplicate = CourtSource(
                court_id=db_session.scalar(
                    select(CourtSource.court_id).where(
                        CourtSource.source_name == SOURCE_NAME,
                        CourtSource.source_identifier
                        == candidate.source_identifier,
                    )
                ),
                source_name=SOURCE_NAME,
                source_identifier=candidate.source_identifier,
                source_url=SOURCE_URL,
                source_type="open_data",
                approval_evidence_url=str(
                    approval.evidence_url
                ),
                approval_verified_at=approval.verified_at,
            )

            db_session.add(duplicate)
            db_session.flush()

def test_import_persists_coordinates(db_session):
    candidate = make_candidate().model_copy(
        update={
            "latitude": 38.9,
            "longitude": -77.0,
        }
    )
    approval = make_approval(candidate)

    with db_session.begin():
        result = import_approved_courts(
            db_session,
            [candidate],
            approvals=[approval],
            apply=True,
        )

        assert result["inserted"] == 1

        source = db_session.scalar(
            select(CourtSource).where(
                CourtSource.source_name == SOURCE_NAME,
                CourtSource.source_identifier
                == candidate.source_identifier,
            )
        )

        assert source is not None

        court = db_session.get(Court, source.court_id)

        assert court is not None
        assert court.latitude == 38.9
        assert court.longitude == -77.0

def test_changed_coordinates_require_review(db_session):
    candidate = make_candidate().model_copy(
        update={
            "latitude": 38.9,
            "longitude": -77.0,
        }
    )
    approval = make_approval(candidate)

    with db_session.begin():
        import_approved_courts(
            db_session,
            [candidate],
            approvals=[approval],
            apply=True,
        )

        changed = candidate.model_copy(
            update={
                "latitude": 38.91,
                "longitude": -77.01,
            }
        )

        with pytest.raises(
            ValueError,
            match="Existing court differs",
        ):
            import_approved_courts(
                db_session,
                [changed],
                approvals=[approval],
                apply=True,
            )