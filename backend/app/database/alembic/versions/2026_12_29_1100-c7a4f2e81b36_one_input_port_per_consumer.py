"""one input port per consumer

Revision ID: c7a4f2e81b36
Revises: b4e7c21f9a30
Create Date: 2026-12-29 11:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c7a4f2e81b36"
down_revision: Union[str, None] = "b4e7c21f9a30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "LOCK TABLE input_ports, input_port_requests IN SHARE ROW EXCLUSIVE MODE"
    )
    op.execute(
        """
        CREATE TEMPORARY TABLE duplicate_input_ports ON COMMIT DROP AS
        SELECT id, kept_id, was_approved
        FROM (
            SELECT id,
                   first_value(id) OVER (consumer ORDER BY created_on, id) AS kept_id,
                   bool_or(status = 'APPROVED') OVER consumer AS was_approved,
                   count(*) OVER consumer AS links
            FROM input_ports
            WHERE dataset_id IS NOT NULL AND consuming_abstract_data_product_id IS NOT NULL
            WINDOW consumer AS (PARTITION BY dataset_id, consuming_abstract_data_product_id)
        ) ranked
        WHERE links > 1
        """
    )
    op.execute(
        """
        UPDATE input_port_requests request
        SET decision = 'CANCELLED',
            decision_note = 'Cancelled during an upgrade: there is a newer request for the same access',
            decided_on = timezone('utc', now())
        FROM (
            SELECT merged.id,
                   row_number() OVER (
                       PARTITION BY duplicate.kept_id
                       ORDER BY merged.created_on DESC, merged.id
                   ) AS position
            FROM input_port_requests merged
            JOIN duplicate_input_ports duplicate ON duplicate.id = merged.input_port_id
            WHERE merged.decision != 'CANCELLED'
        ) ranked
        WHERE request.id = ranked.id AND ranked.position > 1 AND request.decision = 'PENDING'
        """
    )
    op.execute(
        """
        UPDATE input_port_requests request
        SET input_port_id = duplicate.kept_id
        FROM duplicate_input_ports duplicate
        WHERE request.input_port_id = duplicate.id AND duplicate.id != duplicate.kept_id
        """
    )
    op.execute(
        """
        UPDATE input_ports kept
        SET status = CASE
            WHEN duplicate.was_approved THEN 'APPROVED'
            WHEN EXISTS (
                SELECT 1 FROM input_port_requests
                WHERE input_port_id = kept.id AND decision = 'PENDING'
            ) AND NOT EXISTS (
                SELECT 1 FROM input_port_requests
                WHERE input_port_id = kept.id AND decision = 'APPROVED'
            ) THEN 'PENDING'
            ELSE coalesce(
                (
                    SELECT CASE
                        WHEN decision = 'DENIED' THEN 'DENIED'
                        WHEN revoked_at IS NOT NULL THEN 'REVOKED'
                        ELSE 'EXPIRED'
                    END
                    FROM input_port_requests
                    WHERE input_port_id = kept.id AND decision IN ('APPROVED', 'DENIED')
                    ORDER BY created_on DESC
                    LIMIT 1
                ),
                'CANCELLED'
            )
        END
        FROM duplicate_input_ports duplicate
        WHERE kept.id = duplicate.id AND duplicate.id = duplicate.kept_id
        """
    )
    op.execute(
        """
        DELETE FROM input_ports link
        USING duplicate_input_ports duplicate
        WHERE link.id = duplicate.id AND duplicate.id != duplicate.kept_id
        """
    )
    op.create_index(
        "uq_input_ports_abstract_data_product_per_output_port",
        "input_ports",
        ["dataset_id", "consuming_abstract_data_product_id"],
        unique=True,
        postgresql_where=sa.text("consuming_abstract_data_product_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_input_ports_abstract_data_product_per_output_port", table_name="input_ports"
    )
