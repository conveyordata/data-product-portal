"""add technical asset type sharing

Revision ID: a8c3d9690e41
Revises: f29b68078aaa
Create Date: 2026-12-14 12:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.shared.model import utcnow

revision: str = "a8c3d9690e41"
down_revision: Union[str, None] = "f29b68078aaa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    sharing = op.create_table(
        "technical_asset_type_sharing",
        sa.Column("technical_asset_type", sa.String, primary_key=True),
        sa.Column("shareable_with", sa.String, nullable=False),
        sa.Column("created_on", sa.DateTime(timezone=False), server_default=utcnow()),
        sa.Column("updated_on", sa.DateTime(timezone=False), onupdate=utcnow()),
    )
    op.bulk_insert(
        sharing,
        [
            {
                "technical_asset_type": "ParameterStoreTechnicalAssetConfiguration",
                "shareable_with": "none",
            }
        ],
    )


def downgrade() -> None:
    op.drop_table("technical_asset_type_sharing")
