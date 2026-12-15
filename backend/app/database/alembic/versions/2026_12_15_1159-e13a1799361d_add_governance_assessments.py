"""add governance assessments

Revision ID: e13a1799361d
Revises: 7a2e4c9d1f38
Create Date: 2026-12-15 11:59:30.520328

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.shared.model import utcnow

revision: str = "e13a1799361d"
down_revision: Union[str, None] = "7a2e4c9d1f38"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "governance_runs",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column("started_at", sa.DateTime, nullable=False, server_default=utcnow()),
    )
    op.create_table(
        "governance_evaluations",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column(
            "run_id", sa.UUID, sa.ForeignKey("governance_runs.id"), nullable=False
        ),
        sa.Column(
            "data_product_id",
            sa.UUID,
            sa.ForeignKey("data_products.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("evaluated_at", sa.DateTime, nullable=False, server_default=utcnow()),
        sa.Column("score", sa.Float, nullable=False),
        sa.Column("assessment_revision", sa.Integer, nullable=False),
        sa.CheckConstraint(
            "score >= 0 AND score <= 100", name="governance_score_range"
        ),
        sa.CheckConstraint(
            "assessment_revision > 0", name="governance_revision_positive"
        ),
        sa.UniqueConstraint("run_id", "data_product_id", name="governance_run_product"),
    )
    op.create_table(
        "governance_check_results",
        sa.Column(
            "evaluation_id",
            sa.UUID,
            sa.ForeignKey("governance_evaluations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("check_key", sa.String, primary_key=True),
        sa.Column("earned_fraction", sa.Float),
        sa.Column("reason", sa.String),
        sa.Column("observed_at", sa.DateTime, nullable=False),
        sa.Column("observed_count", sa.Integer, nullable=False),
        sa.Column("eligible_count", sa.Integer),
        sa.CheckConstraint(
            "earned_fraction IS NULL OR (earned_fraction >= 0 AND earned_fraction <= 1)",
            name="governance_fraction_range",
        ),
        sa.CheckConstraint(
            "(earned_fraction IS NULL) = (reason IS NOT NULL)",
            name="governance_fraction_reason",
        ),
        sa.CheckConstraint(
            "observed_count >= 0 AND (eligible_count IS NULL OR "
            "(eligible_count >= 0 AND observed_count <= eligible_count))",
            name="governance_counts_range",
        ),
    )
    op.create_table(
        "governance_port_observations",
        sa.Column("evaluation_id", sa.UUID, primary_key=True),
        sa.Column("check_key", sa.String, primary_key=True),
        sa.Column("output_port_id", sa.UUID, primary_key=True),
        sa.Column("summary_id", sa.UUID),
        sa.Column("reported_at", sa.DateTime),
        sa.Column("overall_status", sa.String),
        sa.ForeignKeyConstraint(
            ["evaluation_id", "check_key"],
            [
                "governance_check_results.evaluation_id",
                "governance_check_results.check_key",
            ],
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "(summary_id IS NULL AND reported_at IS NULL AND overall_status IS NULL) OR "
            "(summary_id IS NOT NULL AND reported_at IS NOT NULL AND overall_status IS NOT NULL)",
            name="governance_report_snapshot_complete",
        ),
    )
    op.create_table(
        "governance_resource_references",
        sa.Column("evaluation_id", sa.UUID, primary_key=True),
        sa.Column("check_key", sa.String, primary_key=True),
        sa.Column("kind", sa.String, primary_key=True),
        sa.Column("resource_id", sa.UUID, primary_key=True),
        sa.Column("finding", sa.String, primary_key=True),
        sa.ForeignKeyConstraint(
            ["evaluation_id", "check_key"],
            [
                "governance_check_results.evaluation_id",
                "governance_check_results.check_key",
            ],
            ondelete="CASCADE",
        ),
    )


def downgrade() -> None:
    op.drop_table("governance_resource_references")
    op.drop_table("governance_port_observations")
    op.drop_table("governance_check_results")
    op.drop_table("governance_evaluations")
    op.drop_table("governance_runs")
