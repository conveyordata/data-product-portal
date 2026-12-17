"""add assistant settings

Revision ID: e1f3a5b7c9d2
Revises: d8e2f4a6b1c3
Create Date: 2026-12-17 20:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e1f3a5b7c9d2"
down_revision: Union[str, None] = "d8e2f4a6b1c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "assistant_settings",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organisation_context", sa.Text, nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_table("assistant_settings")
