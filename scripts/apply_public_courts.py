
"""Controlled import of explicitly approved DPR facilities."""

import argparse
from pathlib import Path

from sqlalchemy import text

from app.importers.approvals import load_approvals
from app.importers.dcgis_adapter import load_dpr_candidates
from app.importers.service import import_approved_courts


ROOT = Path(__file__).resolve().parents[1]

DEFAULT_SOURCE = (
    ROOT / "data/source-evaluation/dpr-tennis-candidates.json"
)

DEFAULT_APPROVALS = (
    ROOT / "data/import-approvals/dpr-approved-courts.json"
)

ALLOWED_DATABASE = "dc_tennis_test"


def main(argv: list[str] | None = None) -> int:
    """Import explicitly approved courts into the test database only."""

    parser = argparse.ArgumentParser(
        description=(
            "Controlled DPR court import for isolated testing."
        )
    )

    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE,
    )

    parser.add_argument(
        "--approvals",
        type=Path,
        default=DEFAULT_APPROVALS,
    )

    parser.add_argument(
        "--apply",
        action="store_true",
    )

    parser.add_argument(
        "--database",
        required=True,
    )

    args = parser.parse_args(argv)

    # Database writes must be explicitly requested.
    if not args.apply:
        print("FAIL: Explicit --apply required")
        return 1

    # Preserve the test-only import restriction.
    if args.database != ALLOWED_DATABASE:
        print(
            f"FAIL: Only {ALLOWED_DATABASE} is permitted"
        )
        return 1

    try:
        # Load and validate the approval manifest.
        manifest = load_approvals(args.approvals)

        # Load and validate the saved DPR source records.
        result = load_dpr_candidates(args.source)

        if result["rejected"]:
            raise ValueError(
                "Source batch contains rejected records"
            )

        candidates_by_id = {
            candidate.source_identifier: candidate
            for candidate in result["valid"]
        }

        if len(candidates_by_id) != len(result["valid"]):
            raise ValueError(
                "Duplicate source identifiers"
            )

        approved_candidates = []
        approved_evidence = []

        # Only candidates with matching validated approvals
        # are eligible for the controlled import.
        for approval in manifest.approved_facilities:
            candidate = candidates_by_id.get(
                approval.source_identifier
            )

            if candidate is None:
                raise ValueError(
                    "Approved ID missing from source"
                )

            if candidate.active is not True:
                raise ValueError(
                    "Facility activity unverified"
                )

            approved_candidates.append(
                candidate.model_copy(
                    update={"public_access": True}
                )
            )

            # Preserve the validated approval evidence.
            approved_evidence.append(approval)

        if not approved_candidates:
            print(
                "No approved facilities; no database changes"
            )
            return 0

        # Import database components only when needed.
        from app.db.session import (
            get_engine,
            get_session_factory,
        )

        engine = get_engine()

        try:
            # Verify the configured database name.
            if engine.url.database != ALLOWED_DATABASE:
                raise ValueError(
                    "Database identity mismatch"
                )

            # Verify the identity reported by PostgreSQL.
            with engine.connect() as connection:
                identity = connection.execute(
                    text(
                        """
                        SELECT
                            current_database() AS database_name,
                            current_user AS database_user
                        """
                    )
                ).mappings().one()

            if identity["database_name"] != ALLOWED_DATABASE:
                raise ValueError(
                    "Connected database is not the test database"
                )

            if not identity["database_user"]:
                raise ValueError(
                    "Database user identity is missing"
                )

            SessionLocal = get_session_factory()

            # Commit only if the entire import succeeds.
            # Exceptions trigger transaction rollback.
            with SessionLocal.begin() as db:
                counts = import_approved_courts(
                    db,
                    approved_candidates,
                    approvals=approved_evidence,
                    apply=True,
                )

            print("Inserted:", counts["inserted"])
            print("Unchanged:", counts["unchanged"])

            return 0

        finally:
            engine.dispose()

    except Exception as exc:
        # Avoid printing full exception details because they
        # may contain database credentials or source data.
        print("FAIL: Import aborted")
        print("Error category:", type(exc).__name__)

        return 1


if __name__ == "__main__":
    raise SystemExit(main())