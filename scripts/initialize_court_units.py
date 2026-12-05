"""Initialize logical tennis court units for local development."""

import argparse
import os

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.models import Court, CourtUnit
from app.db.session import get_engine


ALLOWED_DATABASE = "dc_tennis_connect"
ALLOWED_HOST = "127.0.0.1"
ALLOWED_PORT = 5432
ALLOWED_USER = "dc_tennis"

EXPECTED_REVISION = "08ee48828fdd"


def verify_target(engine):
    """Verify the configured local development database."""

    if engine.url.database != ALLOWED_DATABASE:
        raise ValueError("Unexpected database name")

    if engine.url.host != ALLOWED_HOST:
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

        revision = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()

        if revision != EXPECTED_REVISION:
            raise ValueError("Unexpected database revision")


def initialize_units(
    session: Session,
    *,
    apply: bool = False,
) -> dict[str, int]:
    """Plan or initialize logical court units.

    The caller owns transaction commit and rollback.
    Existing court units are never deleted or renumbered.
    """

    if not session.in_transaction():
        raise ValueError(
            "An active database transaction is required"
        )

    statement = select(Court).order_by(Court.id)

    # Serialize cooperating initialization operations.
    if apply:
        statement = statement.with_for_update()

    courts = session.scalars(statement).all()

    counts = {
        "facilities": len(courts),
        "expected_units": 0,
        "missing_units": 0,
        "existing_units": 0,
        "inserted": 0,
        "disabled_new_units": 0,
    }

    pending = []

    # Validate the entire plan before inserting records.
    for court in courts:
        if court.number_of_courts < 1:
            raise ValueError("Invalid facility court count")

        expected_numbers = set(
            range(1, court.number_of_courts + 1)
        )

        counts["expected_units"] += len(expected_numbers)

        existing_units = session.scalars(
            select(CourtUnit)
            .where(CourtUnit.court_id == court.id)
            .order_by(CourtUnit.unit_number)
        ).all()

        existing_numbers = {
            unit.unit_number
            for unit in existing_units
        }

        if len(existing_numbers) != len(existing_units):
            raise ValueError("Duplicate logical court units")

        if not existing_numbers <= expected_numbers:
            raise ValueError(
                "Existing unit numbers exceed facility count"
            )

        is_closed = court.availability_status == "closed"

        if is_closed and any(
            unit.enabled for unit in existing_units
        ):
            raise ValueError(
                "Closed facility has enabled court units"
            )

        counts["existing_units"] += len(existing_units)

        missing_numbers = sorted(
            expected_numbers - existing_numbers
        )

        counts["missing_units"] += len(missing_numbers)

        for number in missing_numbers:
            enabled = not is_closed

            if not enabled:
                counts["disabled_new_units"] += 1

            pending.append(
                (court.id, number, enabled)
            )

    if not apply:
        return counts

    for court_id, number, enabled in pending:
        session.add(
            CourtUnit(
                court_id=court_id,
                unit_number=number,
                enabled=enabled,
            )
        )

    session.flush()

    counts["inserted"] = len(pending)

    return counts


def main(argv: list[str] | None = None) -> int:
    """Execute a dry run or authorized local initialization."""

    parser = argparse.ArgumentParser(
        description=(
            "Initialize logical court units "
            "in the local development database."
        )
    )

    parser.add_argument(
        "--database",
        default=ALLOWED_DATABASE,
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Explicitly authorize database writes",
    )

    args = parser.parse_args(argv)

    try:
        if args.database != ALLOWED_DATABASE:
            raise ValueError(
                f"Only {ALLOWED_DATABASE} is permitted"
            )

        if (
            args.apply
            and os.getenv("ALLOW_COURT_UNIT_INIT") != "1"
        ):
            raise ValueError(
                "ALLOW_COURT_UNIT_INIT=1 is required"
            )

        engine = get_engine()

        try:
            verify_target(engine)

            with Session(engine) as session:
                with session.begin():
                    counts = initialize_units(
                        session,
                        apply=args.apply,
                    )

            for name, count in counts.items():
                print(f"{name}: {count}")

            if not args.apply:
                print("DRY RUN: No database changes")
            else:
                print("PASS: Court-unit initialization complete")

        finally:
            engine.dispose()

        return 0

    except Exception as exc:
        print("FAIL: Court-unit initialization aborted")
        print("Error category:", type(exc).__name__)

        return 1


if __name__ == "__main__":
    raise SystemExit(main())