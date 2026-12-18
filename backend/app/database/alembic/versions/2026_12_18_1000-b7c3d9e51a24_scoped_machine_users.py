"""Scope machine users to a Data Product and give them a hashed token

Revision ID: b7c3d9e51a24
Revises: f29b68078aaa
Create Date: 2026-12-18 10:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7c3d9e51a24"
down_revision: Union[str, None] = "f29b68078aaa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "machine_users",
        sa.Column("data_product_id", sa.UUID(as_uuid=True), nullable=True),
    )
    op.add_column("machine_users", sa.Column("token_hash", sa.String(), nullable=True))
    op.create_foreign_key(
        "machine_users_data_product_id_fkey",
        "machine_users",
        "data_products",
        ["data_product_id"],
        ["id"],
    )
    op.create_index(
        op.f("ix_machine_users_data_product_id"), "machine_users", ["data_product_id"]
    )
    op.create_unique_constraint(
        "machine_users_token_hash_key", "machine_users", ["token_hash"]
    )
    op.create_check_constraint(
        "ck_machine_users_token_requires_scope",
        "machine_users",
        "token_hash IS NULL OR data_product_id IS NOT NULL",
    )
    op.execute(
        """
        UPDATE roles
        SET permissions = permissions || ARRAY[317]
        WHERE scope = 'data_product'
          AND prototype = 2
          AND NOT (permissions @> ARRAY[317])
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE roles
        SET permissions = array_remove(permissions, 317)
        WHERE permissions @> ARRAY[317]
        """
    )
    op.execute(
        """
        DELETE FROM identities
        WHERE id IN (
            SELECT id FROM machine_users WHERE data_product_id IS NOT NULL
        )
        """
    )
    op.drop_constraint(
        "ck_machine_users_token_requires_scope", "machine_users", type_="check"
    )
    op.drop_constraint("machine_users_token_hash_key", "machine_users", type_="unique")
    op.drop_index(op.f("ix_machine_users_data_product_id"), table_name="machine_users")
    op.drop_constraint(
        "machine_users_data_product_id_fkey", "machine_users", type_="foreignkey"
    )
    op.drop_column("machine_users", "token_hash")
    op.drop_column("machine_users", "data_product_id")
