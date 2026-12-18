"""add court source approval provenance

Revision ID: 20f108aa0b87
Revises: 61174a56cf41
Create Date: 2026-11-27 20:16:35.353698

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '20f108aa0b87'
down_revision: Union[str, Sequence[str], None] = '61174a56cf41'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "court_sources",
        sa.Column(
            "approval_evidence_url",
            sa.String(length=1000),
            nullable=True,
        ),
    )

    op.add_column(
        "court_sources",
        sa.Column(
            "approval_verified_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column(
        "court_sources",
        "approval_verified_at",
    )

    op.drop_column(
        "court_sources",
        "approval_evidence_url",
    )