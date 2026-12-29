"""Remove lifecycle

Revision ID: 4876ee73f865
Revises: a8c3d9690e41
Create Date: 2026-12-28 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

from app.shared.model import utcnow

# revision identifiers, used by Alembic.
revision: str = "4876ee73f865"
down_revision: Union[str, None] = "a8c3d9690e41"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("data_products", "lifecycle_id")
    op.drop_column("datasets", "lifecycle_id")
    op.drop_table("data_product_lifecycles")


def downgrade() -> None:
    op.create_table(
        "data_product_lifecycles",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("name", sa.String()),
        sa.Column("value", sa.Integer()),
        sa.Column("color", sa.String()),
        sa.Column("is_default", sa.Boolean(), server_default="false"),
        sa.Column("created_on", sa.DateTime(), server_default=utcnow()),
        sa.Column("updated_on", sa.DateTime()),
        sa.Column("deleted_at", sa.DateTime()),
    )
    for table in ("data_products", "datasets"):
        op.add_column(
            table,
            sa.Column(
                "lifecycle_id",
                UUID,
                sa.ForeignKey("data_product_lifecycles.id", ondelete="SET NULL"),
            ),
        )
    op.execute(
        "INSERT INTO data_product_lifecycles (id, name, value, color, is_default) "
        "VALUES ('00000000-0000-0000-0000-000000000001', 'Draft', 0, 'grey', true)"
    )
