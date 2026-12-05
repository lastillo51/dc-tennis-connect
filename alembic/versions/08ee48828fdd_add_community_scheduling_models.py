"""add community scheduling models

Revision ID: 08ee48828fdd
Revises: 20f108aa0b87
Create Date: 2026-12-03 22:01:08.916830

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "08ee48828fdd"
down_revision: Union[str, Sequence[str], None] = "20f108aa0b87"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create community scheduling tables and constraints."""

    # Required for combining integer court-unit equality
    # with timestamp-range overlap protection.
    op.execute(
        "CREATE EXTENSION IF NOT EXISTS btree_gist"
    )

    # -----------------------------------------------------
    # Player accounts
    # -----------------------------------------------------

    op.create_table(
        "players",
        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "email",
            sa.String(length=254),
            nullable=False,
        ),
        sa.Column(
            "password_hash",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "display_name",
            sa.String(length=100),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "char_length(btrim(display_name)) > 0",
            name="ck_players_display_name_not_blank",
        ),
        sa.CheckConstraint(
            "email = lower(btrim(email)) "
            "AND char_length(email) > 0",
            name="ck_players_email_normalized",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "email",
            name="uq_players_email",
        ),
    )

    # -----------------------------------------------------
    # Individual logical court units
    # -----------------------------------------------------

    op.create_table(
        "court_units",
        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "court_id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "unit_number",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "unit_number >= 1",
            name="ck_court_units_number_positive",
        ),
        sa.ForeignKeyConstraint(
            ["court_id"],
            ["courts.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "court_id",
            "unit_number",
            name="uq_court_units_facility_number",
        ),
    )

    op.create_index(
        op.f("ix_court_units_court_id"),
        "court_units",
        ["court_id"],
        unique=False,
    )

    # -----------------------------------------------------
    # Community bookings
    # -----------------------------------------------------

    op.create_table(
        "community_bookings",
        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "court_unit_id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "player_id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "starts_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "ends_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="confirmed",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "cancelled_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        postgresql.ExcludeConstraint(
            (
                sa.column("court_unit_id"),
                "=",
            ),
            (
                sa.text(
                    "tstzrange(starts_at, ends_at, '[)')"
                ),
                "&&",
            ),
            where=sa.text("status = 'confirmed'"),
            using="gist",
            name="ex_bookings_no_court_overlap",
        ),
        sa.CheckConstraint(
            "(status = 'confirmed' AND cancelled_at IS NULL) "
            "OR "
            "(status = 'cancelled' AND cancelled_at IS NOT NULL)",
            name="ck_bookings_cancellation_state",
        ),
        sa.CheckConstraint(
            "status IN ('confirmed', 'cancelled')",
            name="ck_bookings_valid_status",
        ),
        sa.CheckConstraint(
            "ends_at > starts_at",
            name="ck_bookings_valid_time_range",
        ),
        sa.ForeignKeyConstraint(
            ["court_unit_id"],
            ["court_units.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f("ix_community_bookings_court_unit_id"),
        "community_bookings",
        ["court_unit_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_community_bookings_player_id"),
        "community_bookings",
        ["player_id"],
        unique=False,
    )


def downgrade() -> None:
    """Remove scheduling tables in reverse dependency order."""

    op.drop_index(
        op.f("ix_community_bookings_player_id"),
        table_name="community_bookings",
    )

    op.drop_index(
        op.f("ix_community_bookings_court_unit_id"),
        table_name="community_bookings",
    )

    op.drop_table("community_bookings")

    op.drop_index(
        op.f("ix_court_units_court_id"),
        table_name="court_units",
    )

    op.drop_table("court_units")

    op.drop_table("players")

    # Deliberately retain btree_gist.
    # Other database objects may depend on this extension.