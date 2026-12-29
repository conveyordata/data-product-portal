"""add output port schema property tags

Revision ID: c4e7a91b2d63
Revises: b4e7c21f9a30
Create Date: 2026-12-29 10:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c4e7a91b2d63"
down_revision: Union[str, None] = "b4e7c21f9a30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "output_port_schema_properties",
        sa.Column("tags", sa.ARRAY(sa.Text), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("output_port_schema_properties", "tags")
