import sqlalchemy as sa
from alembic import op
from app.shared.model import utcnow

revision = "bigquery_table_0001"
down_revision = None
branch_labels = None
depends_on = "5477aa0d86f0"

TABLE = "bigquery_table_configurations"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column(
            "id",
            sa.UUID(as_uuid=True),
            sa.ForeignKey("data_output_configurations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("dataset", sa.String(), nullable=False),
        sa.Column("table", sa.String(), nullable=False),
        sa.Column("created_on", sa.DateTime(), server_default=utcnow()),
        sa.Column("updated_on", sa.DateTime(), onupdate=utcnow()),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table(TABLE)
