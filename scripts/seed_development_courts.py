
"""Seed local development with DPR-listed, unverified facilities.

This script is intended exclusively for local development.
It is separate from the evidence-backed approval importer.
"""

import argparse
import os
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.models.court import Court, CourtSource
from app.db.session import get_engine
from app.importers.dcgis_adapter import load_dpr_candidates
from app.importers.service import SOURCE_NAME, SOURCE_URL


ROOT = Path(__file__).resolve().parents[1]

DEFAULT_SOURCE = (
    ROOT / "data/source-evaluation/dpr-tennis-candidates.json"
)

ALLOWED_DATABASE = "dc_tennis_connect"
ALLOWED_HOSTS = {"127.0.0.1"}
ALLOWED_PORT = 5432
ALLOWED_USER = "dc_tennis"


def prepare_candidates(path: Path):
    """Validate source data and select active DPR properties."""

    result = load_dpr_candidates(path)

    if result["rejected"]:
        raise ValueError("Source contains rejected records")

    candidates = result["valid"]

    identifiers = [
        candidate.source_identifier
        for candidate in candidates
    ]

    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Duplicate source identities")

    active = [
        candidate
        for candidate in candidates
        if candidate.active is True
    ]

    excluded = len(candidates) - len(active)

    return active, excluded


def verify_target(engine):
    """Restrict seeding to the local development database."""

    if engine.url.database != ALLOWED_DATABASE:
        raise ValueError("Unexpected database name")

    if engine.url.host not in ALLOWED_HOSTS:
        raise ValueError("Nonlocal database host rejected")

    if engine.url.port != ALLOWED_PORT:
        raise ValueError("Unexpected database port")

    if engine.url.username != ALLOWED_USER:
        raise ValueError("Unexpected database user")

    with engine.connect() as connection:
        identity = connection.execute(
            text("""
                SELECT
                    current_database() AS database_name,
                    current_user AS database_user
            """)
        ).mappings().one()

    if identity["database_name"] != ALLOWED_DATABASE:
        raise ValueError("Connected database mismatch")

    if identity["database_user"] != ALLOWED_USER:
        raise ValueError("Connected database user mismatch")


def seed(session: Session, candidates):
    """Insert development records without overwriting existing data."""

    if not session.in_transaction():
        raise ValueError("An active database transaction is required")

    candidates = list(candidates)

    identifiers = [
        candidate.source_identifier
        for candidate in candidates
    ]

    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Duplicate source identities")

    # Validate the complete batch before writing.
    for candidate in candidates:
        if candidate.source_name != SOURCE_NAME:
            raise ValueError("Unexpected source namespace")

        if candidate.active is not True:
            raise ValueError("Only active properties may be seeded")

    inserted = 0
    unchanged = 0

    for candidate in candidates:
        existing = session.scalar(
            select(CourtSource).where(
                CourtSource.source_name == SOURCE_NAME,
                CourtSource.source_identifier
                == candidate.source_identifier,
            )
        )

        if existing is not None:
            court = session.get(
                Court,
                existing.court_id,
            )

            if court is None:
                raise ValueError(
                    "Source has no associated court"
                )

            if (
                court.name != candidate.name
                or court.address != candidate.address
                or court.number_of_courts
                != candidate.number_of_courts
                or court.latitude != candidate.latitude
                or court.longitude != candidate.longitude
            ):
                raise ValueError(
                    "Existing record differs; manual review required"
                )

            unchanged += 1
            continue

        court = Court(
            name=candidate.name,
            address=candidate.address,
            latitude=candidate.latitude,
            longitude=candidate.longitude,
            number_of_courts=candidate.number_of_courts,
            public_access=False,
            availability_status="unknown",
            reservation_required=None,
        )

        session.add(court)
        session.flush()

        source = CourtSource(
            court_id=court.id,
            source_name=SOURCE_NAME,
            source_identifier=candidate.source_identifier,
            source_url=SOURCE_URL,
            source_type="open_data",
            last_verified_at=None,
            approval_evidence_url=None,
            approval_verified_at=None,
        )

        session.add(source)

        inserted += 1

    session.flush()

    return {
        "inserted": inserted,
        "unchanged": unchanged,
    }


def main(argv: list[str] | None = None) -> int:
    """Execute a dry run or explicitly authorized development seed."""

    parser = argparse.ArgumentParser(
        description=(
            "Seed the local development database "
            "with DPR-listed tennis facilities."
        )
    )

    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE,
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Explicitly authorize database writes",
    )

    parser.add_argument(
        "--database",
        default=ALLOWED_DATABASE,
    )

    args = parser.parse_args(argv)

    try:
        if args.database != ALLOWED_DATABASE:
            raise ValueError(
                f"Only {ALLOWED_DATABASE} is permitted"
            )

        candidates, excluded = prepare_candidates(
            args.source
        )

        print("Eligible active properties:", len(candidates))
        print("Excluded properties:", excluded)

        # Dry-run is the default and does not access PostgreSQL.
        if not args.apply:
            print("DRY RUN: No database changes")
            return 0

        # Database writes require a second explicit authorization.
        if os.getenv("ALLOW_DEV_SEED") != "1":
            raise ValueError(
                "ALLOW_DEV_SEED=1 is required"
            )

        engine = get_engine()

        try:
            verify_target(engine)

            # Commit only when the entire seed operation succeeds.
            # Exceptions trigger transaction rollback.
            with Session(engine) as session:
                with session.begin():
                    counts = seed(
                        session,
                        candidates,
                    )

            print("Inserted:", counts["inserted"])
            print("Unchanged:", counts["unchanged"])

        finally:
            engine.dispose()

        return 0

    except Exception as exc:
        # Avoid exposing database credentials or connection details.
        print("FAIL: Development seed aborted")
        print("Error category:", type(exc).__name__)

        return 1


if __name__ == "__main__":
    raise SystemExit(main())