"""activity scheduled_through

Adds routine_activities.scheduled_through: the last local date whose periods have been
written to routine_occurrences. The recurrence engine fills the schedule in lazily
from the day after it (Phase 5), so no cron job is needed.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-16 21:35:16.510911

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("routine_activities", sa.Column("scheduled_through", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("routine_activities", "scheduled_through")
