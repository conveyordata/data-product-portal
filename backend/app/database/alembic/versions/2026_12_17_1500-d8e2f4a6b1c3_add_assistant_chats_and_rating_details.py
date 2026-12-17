"""add assistant chats and rating details

Revision ID: d8e2f4a6b1c3
Revises: c5d7e1f3a924
Create Date: 2026-12-17 15:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from app.shared.model import utcnow

revision: str = "d8e2f4a6b1c3"
down_revision: Union[str, None] = "c5d7e1f3a924"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "assistant_chats",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column(
            "user_id",
            sa.UUID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String, nullable=False),
        sa.Column("messages", JSONB, nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=False),
            server_default=utcnow(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_assistant_chats_user_id_updated_at",
        "assistant_chats",
        ["user_id", "updated_at"],
    )
    op.add_column("assistant_questions", sa.Column("reason", sa.String))
    op.add_column("assistant_questions", sa.Column("comment", sa.String))
    op.add_column("assistant_questions", sa.Column("question", sa.String))
    op.add_column("assistant_questions", sa.Column("answer", sa.String))


def downgrade() -> None:
    for column in ("answer", "question", "comment", "reason"):
        op.drop_column("assistant_questions", column)
    op.drop_table("assistant_chats")
