"""Add user deactivated_at

Revision ID: 3c9d1e7a5b42
Revises: 85e93623eb33
Create Date: 2026-12-01 16:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3c9d1e7a5b42"
down_revision: Union[str, None] = "85e93623eb33"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("deactivated_at", sa.DateTime(timezone=False), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "deactivated_at")
