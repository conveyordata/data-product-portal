"""make admin eligibility a permission

Revision ID: 5c1f8b2d7a43
Revises: 0e3a7c5d9b21
Create Date: 2026-11-30 13:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "5c1f8b2d7a43"
down_revision: Union[str, None] = "0e3a7c5d9b21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()
    ids = {
        "platform_admins": connection.scalar(
            sa.text(
                """
                INSERT INTO identities (id, type, external_id)
                VALUES (gen_random_uuid(), 'group', 'portal-platform-admins')
                ON CONFLICT (type, external_id) DO UPDATE SET external_id = excluded.external_id
                RETURNING id
                """
            )
        ),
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
            INSERT INTO group_memberships (group_id, member_identity_id)
            SELECT :platform_admins, id FROM users
            WHERE id NOT IN (SELECT id FROM identities WHERE external_id = 'systemaccount_bot')
            AND (can_become_admin OR id IN (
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
    connection.execute(
        sa.text(
            """
            UPDATE roles SET prototype = 0, permissions = array_append(permissions, 116),
                description = 'Lets its holders become admin for at most one hour'
            WHERE id = :admin_role
            """
        ),
        ids,
    )
    connection.execute(
        sa.text(
            """
            INSERT INTO role_assignments_global (id, identity_id, role_id, decision, decided_on)
            VALUES (gen_random_uuid(), :platform_admins, :admin_role, 'APPROVED', timezone('utc', now()))
            """
        ),
        ids,
    )
    op.drop_column("users", "can_become_admin")


def downgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "can_become_admin", sa.Boolean, nullable=False, server_default=sa.false()
        ),
    )
    op.execute(
        """
        UPDATE users SET can_become_admin = TRUE
        WHERE id NOT IN (SELECT id FROM identities WHERE external_id = 'systemaccount_bot')
        AND (EXISTS (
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
        UPDATE roles SET name = 'Admin (' || id || ')'
        WHERE name = 'Admin' AND scope = 'global'
        AND id != '00000000-0000-0000-0000-000000000000'
        """
    )
    op.execute(
        """
        INSERT INTO roles (id, name, scope, prototype, description, permissions)
        VALUES (
            '00000000-0000-0000-0000-000000000000', 'Admin', 'global', 3,
            'Administrators have blanket permissions', ARRAY[]::integer[]
        )
        ON CONFLICT (id) DO UPDATE SET name = excluded.name, prototype = excluded.prototype,
            description = excluded.description, permissions = excluded.permissions
        """
    )
    op.execute(
        """
        DELETE FROM role_assignments_global
        WHERE role_id = '00000000-0000-0000-0000-000000000000'
        """
    )
    op.execute("UPDATE roles SET permissions = array_remove(permissions, 116)")
    op.execute("DELETE FROM events WHERE name = 'admin_access_recovered'")
