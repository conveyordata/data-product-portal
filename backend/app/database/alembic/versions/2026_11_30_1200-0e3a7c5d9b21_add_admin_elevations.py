"""add admin elevations

Revision ID: 0e3a7c5d9b21
Revises: 85e93623eb33
Create Date: 2026-11-30 12:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.shared.model import utcnow

revision: str = "0e3a7c5d9b21"
down_revision: Union[str, None] = "85e93623eb33"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ADMIN_ROLE = sa.text("SELECT id FROM roles WHERE prototype = 3 AND scope = 'global'")


def upgrade() -> None:
    op.create_table(
        "admin_elevations",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column(
            "user_id",
            sa.UUID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=utcnow(),
        ),
        sa.Column("expiry", sa.DateTime(timezone=False), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=False), nullable=True),
    )
    op.create_index("ix_admin_elevations_user_id", "admin_elevations", ["user_id"])

    op.execute(
        """
        INSERT INTO admin_elevations (id, user_id, expiry)
        SELECT gen_random_uuid(), id, NULL
        FROM users
        WHERE id IN (SELECT id FROM identities WHERE external_id = 'systemaccount_bot')
        """
    )
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            UPDATE users SET can_become_admin = TRUE
            WHERE id NOT IN (SELECT id FROM identities WHERE external_id = 'systemaccount_bot')
            AND id IN (
                SELECT identity_id FROM role_assignments_global
                WHERE role_id = :admin_role AND decision = 'APPROVED'
                UNION
                SELECT membership.member_identity_id FROM group_memberships AS membership
                JOIN role_assignments_global AS assignment
                    ON assignment.identity_id = membership.group_id
                WHERE assignment.role_id = :admin_role AND assignment.decision = 'APPROVED'
            )
            """
        ),
        {"admin_role": connection.scalar(_ADMIN_ROLE)},
    )
    op.drop_column("users", "admin_expiry")


def downgrade() -> None:
    op.add_column(
        "users",
        sa.Column("admin_expiry", sa.DateTime(timezone=False), nullable=True),
    )
    op.execute(
        """
        DELETE FROM role_assignments_global
        WHERE role_id IN (SELECT id FROM roles WHERE prototype = 3 AND scope = 'global')
        OR identity_id IN (
            SELECT user_id FROM admin_elevations
            WHERE expiry IS NULL AND revoked_at IS NULL
        )
        """
    )
    op.execute(
        """
        INSERT INTO role_assignments_global (id, identity_id, role_id, decision)
        SELECT DISTINCT ON (elevation.user_id)
            gen_random_uuid(), elevation.user_id, admin_role.id, 'APPROVED'
        FROM admin_elevations AS elevation
        JOIN roles AS admin_role ON admin_role.prototype = 3 AND admin_role.scope = 'global'
        WHERE elevation.expiry IS NULL AND elevation.revoked_at IS NULL
        """
    )
    op.drop_index("ix_admin_elevations_user_id", table_name="admin_elevations")
    op.drop_table("admin_elevations")
