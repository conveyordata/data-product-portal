"""add consuming identity to input ports

Revision ID: b4e7c21f9a30
Revises: a8c3d9690e41
Create Date: 2026-12-22 16:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b4e7c21f9a30"
down_revision: Union[str, None] = "a8c3d9690e41"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "input_ports",
        sa.Column(
            "consuming_identity_id",
            sa.UUID(as_uuid=True),
            sa.ForeignKey("identities.id"),
            nullable=True,
        ),
    )
    op.alter_column("input_ports", "consuming_abstract_data_product_id", nullable=True)
    op.create_check_constraint(
        "ck_input_ports_one_consumer",
        "input_ports",
        "num_nonnulls(consuming_abstract_data_product_id, consuming_identity_id) = 1",
    )
    op.create_index(
        "uq_input_ports_identity_per_output_port",
        "input_ports",
        ["dataset_id", "consuming_identity_id"],
        unique=True,
        postgresql_where=sa.text("consuming_identity_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.execute("DELETE FROM input_ports WHERE consuming_identity_id IS NOT NULL")
    op.drop_index("uq_input_ports_identity_per_output_port", table_name="input_ports")
    op.drop_constraint("ck_input_ports_one_consumer", "input_ports", type_="check")
    op.alter_column("input_ports", "consuming_abstract_data_product_id", nullable=False)
    op.drop_column("input_ports", "consuming_identity_id")
