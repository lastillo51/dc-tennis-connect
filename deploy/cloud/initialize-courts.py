"""Initialize approved public courts in the isolated cloud database."""

import argparse
import os
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.db.models import Court, CourtSource, CourtUnit
from app.db.session import get_engine
from app.importers.approvals import load_approvals
from app.importers.dcgis_adapter import load_dpr_candidates
from app.importers.service import import_approved_courts


EXPECTED_DATABASE = "dc_tennis_cloud"
EXPECTED_HOST = "db"
EXPECTED_PORT = 5432
EXPECTED_USER = "dc_tennis"
EXPECTED_REVISION = "97e9fa1b8428"

APPLICATION_TABLES = (
    "courts",
    "court_sources",
    "court_units",
    "players",
    "player_sessions",
    "player_profiles",
    "community_bookings",
    "match_requests",
)


def require(condition, message):
    """Enforce a deployment safety condition."""

    if not condition:
        raise ValueError(message)


def prepare_candidates(source_path, approvals_path):
    """Validate the complete approved source batch."""

    manifest = load_approvals(approvals_path)
    result = load_dpr_candidates(source_path)

    require(
        not result["rejected"],
        "Source contains rejected records",
    )

    candidates = {
        item.source_identifier: item
        for item in result["valid"]
    }

    require(
        len(candidates) == len(result["valid"]),
        "Duplicate source identifiers",
    )

    approved_candidates = []
    approved_evidence = []
    seen = set()

    for approval in manifest.approved_facilities:
        identifier = approval.source_identifier

        require(
            identifier not in seen,
            "Duplicate approval identifier",
        )

        seen.add(identifier)

        candidate = candidates.get(identifier)

        require(
            candidate is not None,
            "Approved facility missing from source",
        )

        require(
            candidate.active is True,
            "Facility activity unverified",
        )

        require(
            candidate.number_of_courts >= 1,
            "Invalid facility court count",
        )

        approved_candidates.append(
            candidate.model_copy(
                update={"public_access": True}
            )
        )

        approved_evidence.append(approval)

    require(
        bool(approved_candidates),
        "No approved facilities",
    )

    return approved_candidates, approved_evidence


def verify_engine(engine):
    """Reject unexpected database connection settings."""

    require(
        engine.url.database == EXPECTED_DATABASE,
        "Unexpected configured database",
    )

    require(
        engine.url.host == EXPECTED_HOST,
        "Unexpected configured database host",
    )

    require(
        engine.url.port == EXPECTED_PORT,
        "Unexpected configured database port",
    )

    require(
        engine.url.username == EXPECTED_USER,
        "Unexpected configured database user",
    )


def verify_target(session):
    """Verify the actual PostgreSQL identity and schema."""

    identity = session.execute(
        text("""
            SELECT
                current_database() AS database_name,
                current_user AS database_user
        """)
    ).mappings().one()

    require(
        identity["database_name"] == EXPECTED_DATABASE,
        "Connected database mismatch",
    )

    require(
        identity["database_user"] == EXPECTED_USER,
        "Connected database user mismatch",
    )

    revision = session.execute(
        text("SELECT version_num FROM alembic_version")
    ).scalar_one()

    require(
        revision == EXPECTED_REVISION,
        "Unexpected database revision",
    )

    tables = set(
        session.execute(
            text("""
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public'
            """)
        ).scalars()
    )

    require(
        set(APPLICATION_TABLES) <= tables,
        "Required application tables missing",
    )


def verify_empty_database(session):
    """Reject initialization of a populated application database."""

    for table in APPLICATION_TABLES:
        # Table names originate from a fixed internal allowlist.
        count = session.execute(
            text(f"SELECT count(*) FROM public.{table}")
        ).scalar_one()

        require(
            count == 0,
            f"Existing records in {table}",
        )


def initialize_units(session):
    """Initialize logical court units for approved facilities."""

    courts = session.scalars(
        select(Court)
        .order_by(Court.id)
        .with_for_update()
    ).all()

    inserted = 0
    disabled = 0

    for court in courts:
        require(
            court.public_access is True,
            "Unapproved facility encountered",
        )

        require(
            court.number_of_courts >= 1,
            "Invalid court count",
        )

        enabled = court.availability_status != "closed"

        for number in range(
            1,
            court.number_of_courts + 1,
        ):
            session.add(
                CourtUnit(
                    court_id=court.id,
                    unit_number=number,
                    enabled=enabled,
                )
            )

            inserted += 1

            if not enabled:
                disabled += 1

    session.flush()

    return inserted, disabled


def verify_import(session, candidates):
    """Verify the complete import before transaction commit."""

    expected_facilities = len(candidates)

    expected_units = sum(
        item.number_of_courts
        for item in candidates
    )

    facilities = session.scalar(
        select(func.count()).select_from(Court)
    )

    sources = session.scalar(
        select(func.count()).select_from(CourtSource)
    )

    units = session.scalar(
        select(func.count()).select_from(CourtUnit)
    )

    require(
        facilities == expected_facilities,
        "Facility count mismatch",
    )

    require(
        sources == expected_facilities,
        "Source count mismatch",
    )

    require(
        units == expected_units,
        "Logical unit count mismatch",
    )

    source_records = session.scalars(
        select(CourtSource)
    ).all()

    expected_ids = {
        item.source_identifier
        for item in candidates
    }

    actual_ids = {
        item.source_identifier
        for item in source_records
    }

    require(
        actual_ids == expected_ids,
        "Imported source identity mismatch",
    )

    for source in source_records:
        require(
            bool(source.approval_evidence_url),
            "Approval evidence missing",
        )

        require(
            source.approval_verified_at is not None,
            "Approval verification timestamp missing",
        )

    return facilities, sources, units


def main():
    parser = argparse.ArgumentParser(
        description="Initialize the isolated cloud court database."
    )

    parser.add_argument(
        "--source",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--approvals",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--database",
        required=True,
    )

    parser.add_argument(
        "--apply",
        action="store_true",
    )

    args = parser.parse_args()

    engine = None

    try:
        require(
            args.database == EXPECTED_DATABASE,
            "Only the cloud database is permitted",
        )

        candidates, evidence = prepare_candidates(
            args.source,
            args.approvals,
        )

        print("Approved facilities:", len(candidates))

        print(
            "Expected logical units:",
            sum(
                item.number_of_courts
                for item in candidates
            ),
        )

        if not args.apply:
            print("DRY RUN: No database writes performed")
            return 0

        require(
            os.getenv("ALLOW_CLOUD_COURT_INIT") == "1",
            "Explicit cloud initialization authorization required",
        )

        engine = get_engine()

        verify_engine(engine)

        with Session(engine) as session:
            with session.begin():
                verify_target(session)

                # Serialize initialization and prevent concurrent
                # writes while the empty database is populated.
                session.execute(
                    text("""
                        LOCK TABLE
                            courts,
                            court_sources,
                            court_units,
                            players,
                            player_sessions,
                            player_profiles,
                            community_bookings,
                            match_requests
                        IN ACCESS EXCLUSIVE MODE
                    """)
                )

                verify_empty_database(session)

                counts = import_approved_courts(
                    session,
                    candidates,
                    approvals=evidence,
                    apply=True,
                )

                session.flush()

                inserted_units, disabled_units = (
                    initialize_units(session)
                )

                facilities, sources, units = verify_import(
                    session,
                    candidates,
                )

                require(
                    counts["inserted"] == len(candidates),
                    "Unexpected import insertion count",
                )

        print("Facilities:", facilities)
        print("Sources:", sources)
        print("Logical units:", units)
        print("Inserted units:", inserted_units)
        print("Disabled units:", disabled_units)

        print("PASS: Cloud court initialization committed")

        return 0

    except Exception as exc:
        print("FAIL: Cloud initialization aborted")
        print("Error category:", type(exc).__name__)

        if isinstance(exc, ValueError):
            print("Validation:", str(exc))

        return 1

    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())