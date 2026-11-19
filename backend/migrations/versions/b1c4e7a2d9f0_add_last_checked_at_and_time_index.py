"""add monitors.last_checked_at and an index on check_results.checked_at

Revision ID: b1c4e7a2d9f0
Revises: 8299d3ec3f20
Create Date: 2026-11-18

Why:
- last_checked_at lets the checker find due monitors by reading the small
  monitors table, instead of scanning every check result every 5 seconds.
- The checked_at index speeds up "everything older than X" (cleanup) and
  "everything in this time range" queries.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b1c4e7a2d9f0"
down_revision: Union[str, Sequence[str], None] = "8299d3ec3f20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "monitors", sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True)
    )
    # Fill the new column for monitors that already have history,
    # so the checker doesn't think they were never checked.
    op.execute(
        """
        UPDATE monitors m
        SET last_checked_at = (
            SELECT max(r.checked_at) FROM check_results r WHERE r.monitor_id = m.id
        )
        """
    )
    op.create_index("ix_check_results_checked_at", "check_results", ["checked_at"])


def downgrade() -> None:
    op.drop_index("ix_check_results_checked_at", table_name="check_results")
    op.drop_column("monitors", "last_checked_at")
