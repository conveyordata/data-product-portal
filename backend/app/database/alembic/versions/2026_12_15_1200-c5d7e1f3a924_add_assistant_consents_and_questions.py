"""add assistant consents and questions

Revision ID: c5d7e1f3a924
Revises: c41e7a9d2b58
Create Date: 2026-12-15 12:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.shared.model import utcnow

revision: str = "c5d7e1f3a924"
down_revision: Union[str, None] = "c41e7a9d2b58"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "assistant_consents",
        sa.Column(
            "user_id",
            sa.UUID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("recipient", sa.String, primary_key=True),
        sa.Column(
            "given_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=utcnow(),
        ),
    )
    op.create_table(
        "assistant_questions",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column(
            "user_id",
            sa.UUID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "asked_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=utcnow(),
        ),
        sa.Column("model", sa.String, nullable=False),
        sa.Column("outcome", sa.String),
        sa.Column("steps", sa.Integer),
        sa.Column("input_tokens", sa.Integer),
        sa.Column("output_tokens", sa.Integer),
        sa.Column("duration_ms", sa.Integer),
        sa.Column("helpful", sa.Boolean),
    )
    op.create_index(
        "ix_assistant_questions_user_id_asked_at",
        "assistant_questions",
        ["user_id", "asked_at"],
    )


def downgrade() -> None:
    op.drop_table("assistant_questions")
    op.drop_table("assistant_consents")
