"""Baseline revision.

Establishes the migration chain. No tables yet: application tables are added
by the phases that introduce them (users/refresh_tokens arrive in Phase 1).

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-03
"""

from collections.abc import Sequence

revision: str = "0001_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
