"""add admin elevations

Revision ID: 0e3a7c5d9b21
Revises: 4b6d2a8f1c35
Create Date: 2026-11-30 12:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.shared.model import utcnow

revision: str = "0e3a7c5d9b21"
down_revision: Union[str, None] = "4b6d2a8f1c35"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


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
        SELECT gen_random_uuid(), id, LEAST(admin_expiry, timezone('utc', now()) + interval '1 hour')
        FROM users
        WHERE admin_expiry > timezone('utc', now())
        """
    )
    op.execute(
        """
        INSERT INTO admin_elevations (id, user_id, expiry)
        SELECT gen_random_uuid(), id, NULL
        FROM users
        WHERE email = 'systemaccount@noreply.com'
        """
    )
    op.execute(
        """
        UPDATE users SET can_become_admin = TRUE
        WHERE email != 'systemaccount@noreply.com' AND id IN (
            SELECT identity_id FROM role_assignments_global
            WHERE role_id = '00000000-0000-0000-0000-000000000000' AND decision = 'APPROVED'
            UNION
            SELECT membership.member_identity_id FROM group_memberships AS membership
            JOIN role_assignments_global AS assignment
                ON assignment.identity_id = membership.group_id
            WHERE assignment.role_id = '00000000-0000-0000-0000-000000000000'
                AND assignment.decision = 'APPROVED'
        )
        """
    )
    op.drop_column("users", "admin_expiry")


def downgrade() -> None:
    op.add_column(
        "users",
        sa.Column("admin_expiry", sa.DateTime(timezone=False), nullable=True),
    )
    op.execute(
        """
        UPDATE users SET admin_expiry = elevation.expiry
        FROM (
            SELECT user_id, max(expiry) AS expiry FROM admin_elevations
            WHERE revoked_at IS NULL AND expiry > timezone('utc', now())
            GROUP BY user_id
        ) AS elevation
        WHERE users.id = elevation.user_id
        """
    )
    op.execute(
        """
        INSERT INTO role_assignments_global (id, identity_id, role_id, decision)
        SELECT gen_random_uuid(), user_id, '00000000-0000-0000-0000-000000000000', 'APPROVED'
        FROM admin_elevations
        WHERE expiry IS NULL AND revoked_at IS NULL AND NOT EXISTS (
            SELECT 1 FROM role_assignments_global
            WHERE identity_id = admin_elevations.user_id
            AND role_id = '00000000-0000-0000-0000-000000000000'
        )
        """
    )
    op.execute(
        """
        UPDATE users SET can_become_admin = FALSE
        WHERE email != 'systemaccount@noreply.com' AND id IN (
            SELECT identity_id FROM role_assignments_global
            WHERE role_id = '00000000-0000-0000-0000-000000000000' AND decision = 'APPROVED'
            UNION
            SELECT membership.member_identity_id FROM group_memberships AS membership
            JOIN role_assignments_global AS assignment
                ON assignment.identity_id = membership.group_id
            WHERE assignment.role_id = '00000000-0000-0000-0000-000000000000'
                AND assignment.decision = 'APPROVED'
        )
        """
    )
    op.drop_index("ix_admin_elevations_user_id", table_name="admin_elevations")
    op.drop_table("admin_elevations")
