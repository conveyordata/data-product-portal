"""Add an access duration for users and groups

A user or group is not an abstract data product, so the column that says who a
duration is for becomes consumer_type.

Revision ID: 7c3e9a5d2b81
Revises: b4e7c21f9a30
Create Date: 2026-12-31 10:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7c3e9a5d2b81"
down_revision: Union[str, None] = "b4e7c21f9a30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "access_durations",
        "abstract_data_product_type",
        new_column_name="consumer_type",
    )
    op.execute(
        """
        INSERT INTO access_durations (id, consumer_type, access_duration_type, days, is_default, created_on)
        VALUES ('00000000-0000-0000-0001-000000000003', 'identities', 'permanent', null, true, NOW())
        """
    )
    op.add_column(
        "datasets",
        sa.Column(
            "identity_access_duration_type",
            sa.String(),
            nullable=False,
            server_default="permanent",
        ),
    )


def downgrade() -> None:
    op.drop_column("datasets", "identity_access_duration_type")
    op.execute("DELETE FROM access_durations WHERE consumer_type = 'identities'")
    op.alter_column(
        "access_durations",
        "consumer_type",
        new_column_name="abstract_data_product_type",
    )
