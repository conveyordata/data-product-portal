"""one link per technical asset and output port

Revision ID: 5d8b3f1a9c27
Revises: 7a2e4c9d1f38
Create Date: 2026-12-14 10:00:00.000000
"""

from typing import Sequence, Union

from alembic import op

revision: str = "5d8b3f1a9c27"
down_revision: Union[str, None] = "7a2e4c9d1f38"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DELETE FROM data_outputs_datasets
        WHERE id IN (
            SELECT id FROM (
                SELECT id, row_number() OVER (
                    PARTITION BY data_output_id, dataset_id
                    ORDER BY CASE status
                            WHEN 'APPROVED' THEN 0
                            WHEN 'PENDING' THEN 1
                            WHEN 'DENIED' THEN 2
                            ELSE 3
                        END,
                        requested_on DESC NULLS LAST,
                        id
                ) AS rank
                FROM data_outputs_datasets
            ) ranked
            WHERE rank > 1
        )
        """
    )
    op.create_unique_constraint(
        "uq_data_outputs_datasets_link",
        "data_outputs_datasets",
        ["data_output_id", "dataset_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_data_outputs_datasets_link", "data_outputs_datasets", type_="unique"
    )
