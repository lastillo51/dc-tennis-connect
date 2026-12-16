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
AUTHENTICATION_REVISION = "9da3b9ea089f"
MATCHING_REVISION = "c7343380ee2e"
MATCH_LIFECYCLE_REVISION = "97e9fa1b8428"

EXPECTED_REVISION = MATCH_LIFECYCLE_REVISION

ALL_REVISIONS = (
    INITIAL_REVISION,
    SOURCE_IDENTIFIER_REVISION,
    NULLABLE_RESERVATION_REVISION,
    APPROVAL_PROVENANCE_REVISION,
    SCHEDULING_REVISION,
    AUTHENTICATION_REVISION,
    MATCHING_REVISION,
    MATCH_LIFECYCLE_REVISION,
)


def get_script_directory() -> ScriptDirectory:
    """Load the project's Alembic migration directory."""

    config = Config(
        str(PROJECT_ROOT / "alembic.ini")
    )

    return ScriptDirectory.from_config(config)


def test_alembic_configuration_exists():
    assert (PROJECT_ROOT / "alembic.ini").is_file()

    assert (
        PROJECT_ROOT / "alembic" / "env.py"
    ).is_file()


def test_initial_migration_exists():
    script = get_script_directory()

    assert script.get_revision(
        INITIAL_REVISION
    ) is not None


def test_initial_migration_has_no_parent():
    script = get_script_directory()

    revision = script.get_revision(
        INITIAL_REVISION
    )

    assert revision is not None
    assert revision.down_revision is None


def test_source_identifier_migration_has_correct_parent():
    script = get_script_directory()

    revision = script.get_revision(
        SOURCE_IDENTIFIER_REVISION
    )

    assert revision is not None
    assert revision.down_revision == INITIAL_REVISION


def test_nullable_reservation_migration_has_correct_parent():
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
    script = get_script_directory()

    revision = script.get_revision(
        SCHEDULING_REVISION
    )

    assert revision is not None

    assert (
        revision.down_revision
        == APPROVAL_PROVENANCE_REVISION
    )


def test_authentication_session_migration_has_correct_parent():
    """Authentication sessions must follow community scheduling."""

    script = get_script_directory()

    revision = script.get_revision(
        AUTHENTICATION_REVISION
    )

    assert revision is not None

    assert revision.down_revision == SCHEDULING_REVISION


def test_expected_revision_is_current_head():
    script = get_script_directory()

    assert script.get_current_head() == EXPECTED_REVISION

    assert script.get_heads() == [
        EXPECTED_REVISION
    ]


def test_all_migrations_have_upgrade_and_downgrade():
    script = get_script_directory()

    for revision_id in ALL_REVISIONS:
        revision = script.get_revision(revision_id)

        assert revision is not None
        assert callable(revision.module.upgrade)
        assert callable(revision.module.downgrade)


def test_migration_files_are_in_versions_directory():
    script = get_script_directory()

    for revision_id in ALL_REVISIONS:
        revision = script.get_revision(revision_id)

        assert revision is not None

        path = Path(revision.path)

        assert path.parent.name == "versions"
        assert path.suffix == ".py"


def test_complete_migration_chain():
    """All eight revisions must form one linear history."""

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
        (
            AUTHENTICATION_REVISION,
            SCHEDULING_REVISION,
        ),
        (
            MATCHING_REVISION,
            AUTHENTICATION_REVISION,
        ),
        (
            MATCH_LIFECYCLE_REVISION,
            MATCHING_REVISION,
        ),
    )

    for revision_id, expected_parent in expected_chain:
        revision = script.get_revision(revision_id)

        assert revision is not None
        assert revision.down_revision == expected_parent

    assert script.get_current_head() == EXPECTED_REVISION
    assert script.get_heads() == [EXPECTED_REVISION]


def test_matching_migration_has_correct_parent():
    """Matching must follow player authentication."""

    script = get_script_directory()

    revision = script.get_revision(MATCHING_REVISION)

    assert revision is not None
    assert revision.down_revision == AUTHENTICATION_REVISION


def test_match_lifecycle_migration_has_correct_parent():
    """Lifecycle migration must follow player matching."""

    script = get_script_directory()

    revision = script.get_revision(
        MATCH_LIFECYCLE_REVISION
    )

    assert revision is not None
    assert revision.down_revision == MATCHING_REVISION