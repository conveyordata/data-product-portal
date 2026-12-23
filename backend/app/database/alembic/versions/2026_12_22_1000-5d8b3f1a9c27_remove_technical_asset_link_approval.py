"""remove the approval of technical asset links

Revision ID: 5d8b3f1a9c27
Revises: f29b68078aaa
Create Date: 2026-12-22 10:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ENUM as PG_ENUM

revision: str = "5d8b3f1a9c27"
down_revision: Union[str, None] = "f29b68078aaa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM data_outputs_datasets WHERE status IS DISTINCT FROM 'APPROVED'"
    )
    op.execute(
        """
        DELETE FROM data_outputs_datasets
        WHERE id IN (
            SELECT id FROM (
                SELECT id, row_number() OVER (
                    PARTITION BY data_output_id, dataset_id
                    ORDER BY approved_on NULLS LAST, id
                ) AS rank
                FROM data_outputs_datasets
            ) ranked
            WHERE rank > 1
        )
        """
    )
    op.drop_column("data_outputs_datasets", "status")
    op.drop_column("data_outputs_datasets", "requested_on")
    op.drop_column("data_outputs_datasets", "requested_by_id")
    op.drop_column("data_outputs_datasets", "approved_on")
    op.drop_column("data_outputs_datasets", "approved_by_id")
    op.drop_column("data_outputs_datasets", "denied_on")
    op.drop_column("data_outputs_datasets", "denied_by_id")
    op.create_unique_constraint(
        "uq_data_outputs_datasets_link",
        "data_outputs_datasets",
        ["data_output_id", "dataset_id"],
    )
    op.execute(
        """
        UPDATE roles
        SET permissions = array_remove(array_remove(permissions, 409), 410)
        WHERE permissions && ARRAY[409, 410]
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE roles
        SET permissions = permissions || ARRAY[409, 410]
        WHERE scope = 'dataset'
          AND prototype = 2
          AND NOT (permissions && ARRAY[409, 410])
        """
    )
    op.drop_constraint(
        "uq_data_outputs_datasets_link", "data_outputs_datasets", type_="unique"
    )
    op.add_column(
        "data_outputs_datasets",
        sa.Column("requested_on", sa.DateTime(timezone=False)),
    )
    op.add_column(
        "data_outputs_datasets",
        sa.Column("requested_by_id", sa.UUID, sa.ForeignKey("users.id")),
    )
    op.add_column(
        "data_outputs_datasets",
        sa.Column("approved_on", sa.DateTime(timezone=False)),
    )
    op.add_column(
        "data_outputs_datasets",
        sa.Column("approved_by_id", sa.UUID, sa.ForeignKey("users.id")),
    )
    op.add_column(
        "data_outputs_datasets",
        sa.Column("denied_on", sa.DateTime(timezone=False)),
    )
    op.add_column(
        "data_outputs_datasets",
        sa.Column("denied_by_id", sa.UUID, sa.ForeignKey("users.id")),
    )
    op.add_column(
        "data_outputs_datasets",
        sa.Column("status", PG_ENUM(name="decisionstatus", create_type=False)),
    )
    op.execute(
        """
        UPDATE data_outputs_datasets
        SET status = 'APPROVED', requested_on = created_on, approved_on = created_on
        """
    )
