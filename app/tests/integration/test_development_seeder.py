"""PostgreSQL integration tests for development court seeding."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db.models.court import Court, CourtSource
from app.importers.schemas import DPRCourtCandidate
from app.importers.service import SOURCE_NAME, SOURCE_URL
from scripts.seed_development_courts import seed


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_TESTS") != "1",
    reason="Set RUN_DB_TESTS=1 for PostgreSQL integration tests",
)


def make_candidate(**overrides):
    """Create a fictional DPR facility for isolated testing."""

    identifier = uuid4()

    data = {
        "source_identifier": f"DPR_{identifier.int}",
        "global_id": identifier,
        "object_id": 1,
        "name": f"Fictional Seed Court {identifier.hex[:12]}",
        "address": "Example Address, Washington, DC",
        "number_of_courts": 2,
        "active": True,
        "public_access": None,
        "reservation_required": None,
        "latitude": None,
        "longitude": None,
    }

    data.update(overrides)

    return DPRCourtCandidate.model_validate(data)


def find_source(session, candidate):
    """Find the source record associated with a candidate."""

    return session.scalar(
        select(CourtSource).where(
            CourtSource.source_name == SOURCE_NAME,
            CourtSource.source_identifier
            == candidate.source_identifier,
        )
    )


def test_seed_requires_active_transaction(db_session):
    """The caller must explicitly establish a transaction."""

    candidate = make_candidate()

    with pytest.raises(
        ValueError,
        match="An active database transaction is required",
    ):
        seed(db_session, [candidate])


def test_seed_persists_court_and_source(db_session):
    """Seeding must preserve court information and attribution."""

    candidate = make_candidate(
        latitude=38.9,
        longitude=-77.0,
    )

    with db_session.begin():
        result = seed(db_session, [candidate])

        assert result == {
            "inserted": 1,
            "unchanged": 0,
        }

        source = find_source(db_session, candidate)

        assert source is not None
        assert source.source_name == SOURCE_NAME
        assert source.source_url == SOURCE_URL
        assert source.source_type == "open_data"

        court = db_session.get(Court, source.court_id)

        assert court is not None
        assert court.name == candidate.name
        assert court.address == candidate.address
        assert court.number_of_courts == 2
        assert court.latitude == pytest.approx(38.9)
        assert court.longitude == pytest.approx(-77.0)


def test_seed_preserves_unknown_information(db_session):
    """Development data must not invent approval evidence."""

    candidate = make_candidate()

    with db_session.begin():
        seed(db_session, [candidate])

        source = find_source(db_session, candidate)

        assert source is not None
        assert source.approval_evidence_url is None
        assert source.approval_verified_at is None
        assert source.last_verified_at is None

        court = db_session.get(Court, source.court_id)

        assert court is not None
        assert court.public_access is False
        assert court.reservation_required is None
        assert court.availability_status == "unknown"
        assert court.latitude is None
        assert court.longitude is None


def test_repeated_seed_is_idempotent(db_session):
    """Repeated seeding must not create duplicate records."""

    candidate = make_candidate()

    with db_session.begin():
        first = seed(db_session, [candidate])

        original_source = find_source(db_session, candidate)
        assert original_source is not None

        original_court_id = original_source.court_id

        second = seed(db_session, [candidate])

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
        assert sources[0].court_id == original_court_id

        courts = db_session.scalars(
            select(Court).where(
                Court.name == candidate.name,
                Court.address == candidate.address,
            )
        ).all()

        assert len(courts) == 1


@pytest.mark.parametrize("active", [False, None])
def test_nonactive_candidates_are_rejected(
    db_session,
    active,
):
    """Inactive and unknown-active records must not be seeded."""

    candidate = make_candidate(active=active)

    with db_session.begin():
        with pytest.raises(
            ValueError,
            match="Only active properties may be seeded",
        ):
            seed(db_session, [candidate])

        assert find_source(db_session, candidate) is None


def test_duplicate_candidate_batch_is_rejected(db_session):
    """Duplicate identities must be rejected before insertion."""

    candidate = make_candidate()

    with db_session.begin():
        with pytest.raises(
            ValueError,
            match="Duplicate source identities",
        ):
            seed(
                db_session,
                [candidate, candidate],
            )

        assert find_source(db_session, candidate) is None


def test_changed_existing_record_requires_review(db_session):
    """Seeding must not silently overwrite existing records."""

    candidate = make_candidate()

    with db_session.begin():
        seed(db_session, [candidate])

        changed = candidate.model_copy(
            update={"name": "Changed Fictional Court"}
        )

        with pytest.raises(
            ValueError,
            match="Existing record differs",
        ):
            seed(db_session, [changed])

        source = find_source(db_session, candidate)

        assert source is not None

        court = db_session.get(Court, source.court_id)

        assert court.name == candidate.name


def test_failed_seed_rolls_back_court_and_source(db_session):
    """A failed transaction must leave no partial records."""

    candidate = make_candidate()

    with pytest.raises(
        RuntimeError,
        match="Simulated transaction failure",
    ):
        with db_session.begin():
            result = seed(db_session, [candidate])

            assert result["inserted"] == 1
            assert find_source(db_session, candidate) is not None

            raise RuntimeError("Simulated transaction failure")

    assert find_source(db_session, candidate) is None

    court = db_session.scalar(
        select(Court).where(
            Court.name == candidate.name,
            Court.address == candidate.address,
        )
    )

    assert court is None