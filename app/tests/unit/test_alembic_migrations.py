"""Unit tests for DC Tennis Connect Alembic migrations."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


PROJECT_ROOT = Path(__file__).resolve().parents[3]

INITIAL_REVISION = "70a0a04f5a58"
SOURCE_IDENTIFIER_REVISION = "b83f1c2d9a60"
NULLABLE_RESERVATION_REVISION = "61174a56cf41"
APPROVAL_PROVENANCE_REVISION = "20f108aa0b87"
SCHEDULING_REVISION = "08ee48828fdd"

EXPECTED_REVISION = SCHEDULING_REVISION

ALL_REVISIONS = (
    INITIAL_REVISION,
    SOURCE_IDENTIFIER_REVISION,
    NULLABLE_RESERVATION_REVISION,
    APPROVAL_PROVENANCE_REVISION,
    SCHEDULING_REVISION,
)


def get_script_directory() -> ScriptDirectory:
    """Load the project's Alembic migration directory."""

    config = Config(str(PROJECT_ROOT / "alembic.ini"))

    return ScriptDirectory.from_config(config)


def test_alembic_configuration_exists():
    """Verify the Alembic configuration and environment exist."""

    assert (PROJECT_ROOT / "alembic.ini").is_file()
    assert (PROJECT_ROOT / "alembic" / "env.py").is_file()


def test_initial_migration_exists():
    """Verify the initial database migration exists."""

    script = get_script_directory()

    assert script.get_revision(INITIAL_REVISION) is not None


def test_initial_migration_has_no_parent():
    """The initial migration must be the root revision."""

    script = get_script_directory()

    revision = script.get_revision(INITIAL_REVISION)

    assert revision is not None
    assert revision.down_revision is None


def test_source_identifier_migration_has_correct_parent():
    """Source identity must follow the initial schema."""

    script = get_script_directory()

    revision = script.get_revision(
        SOURCE_IDENTIFIER_REVISION
    )

    assert revision is not None
    assert revision.down_revision == INITIAL_REVISION


def test_nullable_reservation_migration_has_correct_parent():
    """Nullable reservation must follow source identity."""

    script = get_script_directory()

    revision = script.get_revision(
        NULLABLE_RESERVATION_REVISION
    )

    assert revision is not None
    assert (
        revision.down_revision
        == SOURCE_IDENTIFIER_REVISION
    )


def test_approval_provenance_migration_has_correct_parent():
    """Approval provenance must follow nullable reservation."""

    script = get_script_directory()

    revision = script.get_revision(
        APPROVAL_PROVENANCE_REVISION
    )

    assert revision is not None
    assert (
        revision.down_revision
        == NULLABLE_RESERVATION_REVISION
    )


def test_scheduling_migration_has_correct_parent():
    """Scheduling must follow approval provenance."""

    script = get_script_directory()

    revision = script.get_revision(
        SCHEDULING_REVISION
    )

    assert revision is not None
    assert (
        revision.down_revision
        == APPROVAL_PROVENANCE_REVISION
    )


def test_expected_revision_is_current_head():
    """Verify there is exactly one expected migration head."""

    script = get_script_directory()

    assert script.get_current_head() == EXPECTED_REVISION
    assert script.get_heads() == [EXPECTED_REVISION]


def test_all_migrations_have_upgrade_and_downgrade():
    """Every migration must implement both operations."""

    script = get_script_directory()

    for revision_id in ALL_REVISIONS:
        revision = script.get_revision(revision_id)

        assert revision is not None
        assert callable(revision.module.upgrade)
        assert callable(revision.module.downgrade)


def test_migration_files_are_in_versions_directory():
    """All migration files must reside in alembic/versions."""

    script = get_script_directory()

    for revision_id in ALL_REVISIONS:
        revision = script.get_revision(revision_id)

        assert revision is not None

        path = Path(revision.path)

        assert path.parent.name == "versions"
        assert path.suffix == ".py"


def test_complete_migration_chain():
    """All five revisions must form one linear history."""

    script = get_script_directory()

    expected_chain = (
        (INITIAL_REVISION, None),
        (
            SOURCE_IDENTIFIER_REVISION,
            INITIAL_REVISION,
        ),
        (
            NULLABLE_RESERVATION_REVISION,
            SOURCE_IDENTIFIER_REVISION,
        ),
        (
            APPROVAL_PROVENANCE_REVISION,
            NULLABLE_RESERVATION_REVISION,
        ),
        (
            SCHEDULING_REVISION,
            APPROVAL_PROVENANCE_REVISION,
        ),
    )

    for revision_id, expected_parent in expected_chain:
        revision = script.get_revision(revision_id)

        assert revision is not None
        assert revision.down_revision == expected_parent

    actual_revisions = tuple(
        revision.revision
        for revision in script.walk_revisions()
    )

    assert actual_revisions == tuple(
        reversed(ALL_REVISIONS)
    )

    assert script.get_current_head() == EXPECTED_REVISION
    assert script.get_heads() == [EXPECTED_REVISION]