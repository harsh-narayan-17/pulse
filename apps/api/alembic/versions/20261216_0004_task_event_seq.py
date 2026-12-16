"""task event seq

Adds task_events.seq, an identity column giving each event its insertion order.
Events written in the same transaction share created_at, so task history is ordered
by seq (Phase 6). Existing rows are numbered in (created_at, id) order.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-16 22:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("task_events", sa.Column("seq", sa.BigInteger(), nullable=True))
    op.execute(
        """
        UPDATE task_events SET seq = numbered.n
        FROM (SELECT id, row_number() OVER (ORDER BY created_at, id) AS n FROM task_events)
            AS numbered
        WHERE task_events.id = numbered.id
        """
    )
    op.alter_column("task_events", "seq", nullable=False)
    op.execute("ALTER TABLE task_events ALTER COLUMN seq ADD GENERATED ALWAYS AS IDENTITY")
    op.execute(
        "SELECT setval(pg_get_serial_sequence('task_events', 'seq'), "
        "COALESCE((SELECT max(seq) FROM task_events), 0) + 1, false)"
    )
    op.create_unique_constraint(op.f("uq_task_events_seq"), "task_events", ["seq"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_task_events_seq"), "task_events", type_="unique")
    op.drop_column("task_events", "seq")
