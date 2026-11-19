"""add success rules to monitors, and degraded/attempts to check results

Revision ID: c3d5f8b1e2a4
Revises: b1c4e7a2d9f0
Create Date: 2026-11-18

- monitors.expected_status_code: if set, ONLY this status counts as success
  (otherwise any status below 400 does).
- monitors.degraded_threshold_ms: if set, a successful check slower than
  this is marked "degraded" (up, but slow).
- check_results.is_degraded: was this check successful but slow?
- check_results.attempts: 1 = first try, 2 = needed a retry.

Existing rows get safe defaults (not degraded, 1 attempt), so old history
keeps meaning exactly what it meant before.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c3d5f8b1e2a4"
down_revision: Union[str, Sequence[str], None] = "b1c4e7a2d9f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("monitors", sa.Column("expected_status_code", sa.Integer(), nullable=True))
    op.add_column("monitors", sa.Column("degraded_threshold_ms", sa.Integer(), nullable=True))
    op.add_column(
        "check_results",
        sa.Column("is_degraded", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "check_results",
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade() -> None:
    op.drop_column("check_results", "attempts")
    op.drop_column("check_results", "is_degraded")
    op.drop_column("monitors", "degraded_threshold_ms")
    op.drop_column("monitors", "expected_status_code")
