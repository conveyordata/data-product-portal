"""add domain role assignments

Revision ID: 7a2e4c9d1f38
Revises: 3c9d1e7a5b42
Create Date: 2026-12-08 10:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.shared.model import utcnow

revision: str = "7a2e4c9d1f38"
down_revision: Union[str, None] = "3c9d1e7a5b42"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "role_assignments_domain",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column("domain_id", sa.UUID, sa.ForeignKey("domains.id"), nullable=False),
        sa.Column(
            "identity_id", sa.UUID, sa.ForeignKey("identities.id"), nullable=False
        ),
        sa.Column("role_id", sa.UUID, sa.ForeignKey("roles.id"), nullable=False),
        sa.Column("created_on", sa.DateTime(timezone=False), server_default=utcnow()),
        sa.Column("updated_on", sa.DateTime(timezone=False)),
        sa.UniqueConstraint(
            "domain_id", "identity_id", name="unique_domain_assignment"
        ),
    )
    # Domain roles had no effect until now; from here on they hold domain actions only.
    op.execute(
        """
        UPDATE roles SET permissions = ARRAY(
            SELECT p FROM unnest(permissions) AS p WHERE p BETWEEN 200 AND 299
        )
        WHERE scope = 'domain'
        """
    )
    op.execute(
        """
        UPDATE roles SET name = 'Owner (' || id || ')'
        WHERE name = 'Owner' AND scope = 'domain'
        """
    )
    op.execute(
        """
        INSERT INTO roles (id, name, scope, prototype, description, permissions)
        VALUES (
            gen_random_uuid(), 'Owner', 'domain', 2, 'The owner of a Domain',
            ARRAY[201, 202, 203]
        )
        """
    )


def downgrade() -> None:
    op.drop_table("role_assignments_domain")
    op.execute("DELETE FROM roles WHERE scope = 'domain' AND prototype = 2")
    op.execute(
        """
        UPDATE roles SET name = 'Owner'
        WHERE name = 'Owner (' || id || ')' AND scope = 'domain'
        """
    )
    op.execute(
        """
        UPDATE roles SET permissions = ARRAY(
            SELECT p FROM unnest(permissions) AS p WHERE p NOT BETWEEN 200 AND 299
        )
        """
    )
