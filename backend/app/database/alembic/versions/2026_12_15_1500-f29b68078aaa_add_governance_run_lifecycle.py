"""add governance run lifecycle

Revision ID: f29b68078aaa
Revises: e13a1799361d
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.shared.model import utcnow

revision: str = "f29b68078aaa"
down_revision: Union[str, None] = "e13a1799361d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("governance_runs", sa.Column("scheduled_for", sa.Date()))
    op.add_column("governance_runs", sa.Column("completed_at", sa.DateTime()))
    op.add_column(
        "governance_runs",
        sa.Column("status", sa.String(), nullable=False, server_default="completed"),
    )
    op.create_unique_constraint(
        "governance_run_schedule", "governance_runs", ["scheduled_for"]
    )
    op.create_check_constraint(
        "governance_run_status",
        "governance_runs",
        "status IN ('running', 'completed', 'failed', 'interrupted')",
    )
    op.create_table(
        "governance_evaluation_failures",
        sa.Column(
            "run_id", sa.UUID, sa.ForeignKey("governance_runs.id"), primary_key=True
        ),
        sa.Column(
            "data_product_id",
            sa.UUID,
            sa.ForeignKey("data_products.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("failed_at", sa.DateTime, nullable=False, server_default=utcnow()),
        sa.Column("error_type", sa.String, nullable=False),
    )
    op.alter_column("governance_runs", "status", server_default=None)


def downgrade() -> None:
    op.drop_table("governance_evaluation_failures")
    op.drop_constraint("governance_run_status", "governance_runs", type_="check")
    op.drop_constraint("governance_run_schedule", "governance_runs", type_="unique")
    op.drop_column("governance_runs", "status")
    op.drop_column("governance_runs", "completed_at")
    op.drop_column("governance_runs", "scheduled_for")
