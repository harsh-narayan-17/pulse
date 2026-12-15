"""baseline

Empty starting revision proving the migration pipeline works.
Phase 1 adds the Pulse schema on top of this.

Revision ID: 0001
Revises: 
Create Date: 2026-12-15 23:29:06.592400

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
