import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.shared.model import utcnow

revision = "editable_0001_create"
down_revision = None
branch_labels = None
depends_on = "d7b8c9e0f123"

TABLE = "editable_technical_asset_configurations"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("data_output_configurations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("path", sa.String(), nullable=False),
        sa.Column("zone", sa.String(), nullable=False, server_default="landing"),
        sa.Column(
            "feature_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("feature_note", sa.String(), nullable=False, server_default=""),
        sa.Column("max_requests", sa.Integer(), nullable=True),
        sa.Column(
            "hidden_marker", sa.String(), nullable=False, server_default="internal"
        ),
        sa.Column("created_on", sa.DateTime(timezone=False), server_default=utcnow()),
        sa.Column("updated_on", sa.DateTime(timezone=False), onupdate=utcnow()),
        sa.Column("deleted_at", sa.DateTime(timezone=False), nullable=True),
    )


def downgrade() -> None:
    op.drop_table(TABLE)
