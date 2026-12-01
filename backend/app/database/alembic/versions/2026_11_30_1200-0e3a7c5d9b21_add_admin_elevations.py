"""add admin elevations and make admin eligibility a permission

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

_PLATFORM_ADMINS = sa.text(
    "SELECT id FROM identities WHERE type = 'group' AND external_id = 'portal-platform-admins'"
)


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
        INSERT INTO roles (id, name, scope, prototype, description, permissions)
        VALUES (
            gen_random_uuid(), 'Can become admin', 'global', 0,
            'Lets its holders become admin for at most one hour', ARRAY[116]
        )
        ON CONFLICT (name, scope) DO UPDATE
        SET permissions = array_append(roles.permissions, 116)
        WHERE NOT 116 = ANY(roles.permissions)
        """
    )
    op.execute(
        """
        INSERT INTO identities (id, type, external_id)
        VALUES (gen_random_uuid(), 'group', 'portal-platform-admins')
        ON CONFLICT (type, external_id) DO NOTHING
        """
    )
    connection = op.get_bind()
    ids = {
        "platform_admins": connection.scalar(_PLATFORM_ADMINS),
        "admin_role": connection.scalar(
            sa.text("SELECT id FROM roles WHERE prototype = 3 AND scope = 'global'")
        ),
    }
    connection.execute(
        sa.text(
            """
            INSERT INTO groups (id, display_name)
            VALUES (:platform_admins, 'Platform admins')
            ON CONFLICT (id) DO NOTHING
            """
        ),
        ids,
    )
    connection.execute(
        sa.text(
            "DELETE FROM role_assignments_global WHERE identity_id = :platform_admins"
        ),
        ids,
    )
    connection.execute(
        sa.text(
            """
            INSERT INTO role_assignments_global (id, identity_id, role_id, decision, decided_on)
            SELECT gen_random_uuid(), :platform_admins, id, 'APPROVED', timezone('utc', now())
            FROM roles WHERE name = 'Can become admin' AND scope = 'global'
            """
        ),
        ids,
    )
    connection.execute(
        sa.text(
            """
            INSERT INTO group_memberships (group_id, member_identity_id)
            SELECT :platform_admins, id FROM users
            WHERE email != 'systemaccount@noreply.com' AND (can_become_admin OR id IN (
                SELECT identity_id FROM role_assignments_global
                WHERE role_id = :admin_role AND decision = 'APPROVED'
                UNION
                SELECT membership.member_identity_id FROM group_memberships AS membership
                JOIN role_assignments_global AS assignment
                    ON assignment.identity_id = membership.group_id
                WHERE assignment.role_id = :admin_role AND assignment.decision = 'APPROVED'
            ))
            ON CONFLICT DO NOTHING
            """
        ),
        ids,
    )
    connection.execute(
        sa.text("DELETE FROM role_assignments_global WHERE role_id = :admin_role"), ids
    )
    connection.execute(sa.text("DELETE FROM roles WHERE id = :admin_role"), ids)
    op.drop_column("users", "admin_expiry")
    op.drop_column("users", "can_become_admin")


def downgrade() -> None:
    op.add_column(
        "users",
        sa.Column("admin_expiry", sa.DateTime(timezone=False), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "can_become_admin", sa.Boolean, nullable=False, server_default=sa.false()
        ),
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
        UPDATE users SET can_become_admin = TRUE
        WHERE email != 'systemaccount@noreply.com' AND (EXISTS (
            SELECT 1 FROM roles
            WHERE prototype = 1 AND scope = 'global' AND 116 = ANY(permissions)
        ) OR id IN (
            SELECT assignment.identity_id FROM role_assignments_global AS assignment
            JOIN roles ON roles.id = assignment.role_id
            WHERE 116 = ANY(roles.permissions) AND assignment.decision = 'APPROVED'
            UNION
            SELECT membership.member_identity_id FROM group_memberships AS membership
            JOIN role_assignments_global AS assignment
                ON assignment.identity_id = membership.group_id
            JOIN roles ON roles.id = assignment.role_id
            WHERE 116 = ANY(roles.permissions) AND assignment.decision = 'APPROVED'
        ))
        """
    )
    op.execute(
        """
        UPDATE roles SET name = 'Admin (custom)'
        WHERE name = 'Admin' AND scope = 'global'
        AND id != '00000000-0000-0000-0000-000000000000'
        """
    )
    op.execute(
        """
        INSERT INTO roles (id, name, scope, prototype, description, permissions)
        VALUES (
            '00000000-0000-0000-0000-000000000000', 'Admin', 'global', 3,
            'Global admin role', ARRAY[]::integer[]
        )
        ON CONFLICT (id) DO NOTHING
        """
    )
    op.execute(
        """
        DELETE FROM role_assignments_global
        WHERE identity_id IN (
            SELECT user_id FROM admin_elevations
            WHERE expiry IS NULL AND revoked_at IS NULL
        )
        """
    )
    op.execute(
        """
        INSERT INTO role_assignments_global (id, identity_id, role_id, decision)
        SELECT DISTINCT ON (user_id)
            gen_random_uuid(), user_id, '00000000-0000-0000-0000-000000000000', 'APPROVED'
        FROM admin_elevations
        WHERE expiry IS NULL AND revoked_at IS NULL
        """
    )
    connection = op.get_bind()
    platform_admins = {"platform_admins": connection.scalar(_PLATFORM_ADMINS)}
    connection.execute(
        sa.text(
            "DELETE FROM role_assignments_global WHERE identity_id = :platform_admins"
        ),
        platform_admins,
    )
    op.execute("UPDATE roles SET permissions = array_remove(permissions, 116)")
    op.execute(
        """
        DELETE FROM roles
        WHERE name = 'Can become admin' AND scope = 'global'
        AND permissions = ARRAY[]::integer[]
        AND NOT EXISTS (
            SELECT 1 FROM role_assignments_global WHERE role_id = roles.id
        )
        """
    )
    op.execute("DELETE FROM events WHERE name = 'admin_access_recovered'")
    op.drop_index("ix_admin_elevations_user_id", table_name="admin_elevations")
    op.drop_table("admin_elevations")
