"""extend match request lifecycle

Revision ID: 97e9fa1b8428
Revises: c7343380ee2e
Create Date: 2026-12-12 22:21:37.498991

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '97e9fa1b8428'
down_revision: Union[str, Sequence[str], None] = 'c7343380ee2e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


OLD_STATE_CONSTRAINT = (
    "(status = 'pending' "
    "AND responded_at IS NULL "
    "AND cancelled_at IS NULL) OR "
    "(status IN ('accepted', 'declined') "
    "AND responded_at IS NOT NULL "
    "AND cancelled_at IS NULL) OR "
    "(status = 'cancelled' "
    "AND cancelled_at IS NOT NULL)"
)


NEW_STATE_CONSTRAINT = (
    "(status = 'pending' "
    "AND responded_at IS NULL "
    "AND cancelled_at IS NULL "
    "AND completed_at IS NULL "
    "AND expired_at IS NULL) OR "
    "(status IN ('accepted', 'declined') "
    "AND responded_at IS NOT NULL "
    "AND cancelled_at IS NULL "
    "AND completed_at IS NULL "
    "AND expired_at IS NULL) OR "
    "(status = 'cancelled' "
    "AND cancelled_at IS NOT NULL "
    "AND completed_at IS NULL "
    "AND expired_at IS NULL) OR "
    "(status = 'completed' "
    "AND responded_at IS NOT NULL "
    "AND booking_id IS NOT NULL "
    "AND completed_at IS NOT NULL "
    "AND cancelled_at IS NULL "
    "AND expired_at IS NULL) OR "
    "(status = 'expired' "
    "AND expired_at IS NOT NULL "
    "AND cancelled_at IS NULL "
    "AND completed_at IS NULL)"
)


def upgrade() -> None:
    """Extend the match invitation lifecycle."""

    op.add_column(
        "match_requests",
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "match_requests",
        sa.Column(
            "expired_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.drop_constraint(
        "ck_match_requests_state_timestamps",
        "match_requests",
        type_="check",
    )

    op.drop_constraint(
        "ck_match_requests_status",
        "match_requests",
        type_="check",
    )

    op.create_check_constraint(
        "ck_match_requests_status",
        "match_requests",
        "status IN "
        "('pending', 'accepted', 'declined', "
        "'cancelled', 'completed', 'expired')",
    )

    op.create_check_constraint(
        "ck_match_requests_state_timestamps",
        "match_requests",
        NEW_STATE_CONSTRAINT,
    )

    op.create_check_constraint(
        "ck_match_requests_completion_time",
        "match_requests",
        "completed_at IS NULL "
        "OR completed_at >= created_at",
    )

    op.create_check_constraint(
        "ck_match_requests_completion_order",
        "match_requests",
        "completed_at IS NULL "
        "OR responded_at IS NULL "
        "OR completed_at >= responded_at",
    )

    op.create_check_constraint(
        "ck_match_requests_expiration_time",
        "match_requests",
        "expired_at IS NULL "
        "OR expired_at >= created_at",
    )

    op.create_check_constraint(
        "ck_match_requests_expiration_order",
        "match_requests",
        "expired_at IS NULL "
        "OR responded_at IS NULL "
        "OR expired_at >= responded_at",
    )


def downgrade() -> None:
    """Restore the previous invitation lifecycle."""

    # Refuse a lossy downgrade once new lifecycle
    # states contain historical records.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM match_requests
                WHERE status IN ('completed', 'expired')
            ) THEN
                RAISE EXCEPTION
                    'Cannot downgrade: terminal match history exists';
            END IF;
        END;
        $$;
        """
    )

    for name in (
        "ck_match_requests_completion_time",
        "ck_match_requests_completion_order",
        "ck_match_requests_expiration_time",
        "ck_match_requests_expiration_order",
        "ck_match_requests_state_timestamps",
        "ck_match_requests_status",
    ):
        op.drop_constraint(
            name,
            "match_requests",
            type_="check",
        )

    op.create_check_constraint(
        "ck_match_requests_status",
        "match_requests",
        "status IN "
        "('pending', 'accepted', 'declined', 'cancelled')",
    )

    op.create_check_constraint(
        "ck_match_requests_state_timestamps",
        "match_requests",
        OLD_STATE_CONSTRAINT,
    )

    op.drop_column(
        "match_requests",
        "expired_at",
    )

    op.drop_column(
        "match_requests",
        "completed_at",
    )