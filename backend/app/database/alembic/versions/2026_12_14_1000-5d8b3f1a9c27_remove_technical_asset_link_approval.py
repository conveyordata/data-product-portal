"""remove the approval of technical asset links

Revision ID: 5d8b3f1a9c27
Revises: 7a2e4c9d1f38
Create Date: 2026-12-14 10:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ENUM as PG_ENUM

revision: str = "5d8b3f1a9c27"
down_revision: Union[str, None] = "7a2e4c9d1f38"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DECISION_COLUMNS = ("requested", "approved", "denied")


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
    for decision in DECISION_COLUMNS:
        op.drop_column("data_outputs_datasets", f"{decision}_on")
        op.drop_column("data_outputs_datasets", f"{decision}_by_id")
    op.create_unique_constraint(
        "uq_data_outputs_datasets_link",
        "data_outputs_datasets",
        ["data_output_id", "dataset_id"],
    )
    op.execute(
        """
        UPDATE roles
        SET permissions = array_remove(permissions, 409)
        WHERE permissions @> ARRAY[409]
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE roles
        SET permissions = permissions || ARRAY[409]
        WHERE scope = 'dataset'
          AND permissions @> ARRAY[410]
          AND NOT (permissions @> ARRAY[409])
        """
    )
    op.drop_constraint(
        "uq_data_outputs_datasets_link", "data_outputs_datasets", type_="unique"
    )
    for decision in DECISION_COLUMNS:
        op.add_column(
            "data_outputs_datasets",
            sa.Column(f"{decision}_on", sa.DateTime(timezone=False)),
        )
        op.add_column(
            "data_outputs_datasets",
            sa.Column(f"{decision}_by_id", sa.UUID, sa.ForeignKey("users.id")),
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
