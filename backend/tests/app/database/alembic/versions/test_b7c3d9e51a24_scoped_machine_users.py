from uuid import uuid4

import pytest
from sqlalchemy import column, insert, select, table

from app.core.authz.actions import AuthorizationAction as Action
from tests import engine
from tests.migration_util import before_migration

REVISION = "b7c3d9e51a24"

pytestmark = pytest.mark.commits

roles = table(
    "roles",
    column("id"),
    column("name"),
    column("scope"),
    column("prototype"),
    column("description"),
    column("permissions"),
)


def test_upgrade__adds_machine_user_action_to_data_product_owner_roles_only():
    custom_role = uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(
            insert(roles),
            [
                {
                    "id": custom_role,
                    "name": "custom",
                    "scope": "data_product",
                    "prototype": 0,
                    "description": "",
                    "permissions": [301],
                }
            ],
        )

    with engine.begin() as connection:
        permissions = dict(
            connection.execute(
                select(roles.c.id, roles.c.permissions).where(
                    roles.c.scope == "data_product"
                )
            ).all()
        )
        owners = connection.execute(
            select(roles.c.permissions).where(
                roles.c.scope == "data_product", roles.c.prototype == 2
            )
        ).scalars()
        assert permissions[custom_role] == [Action.DATA_PRODUCT__UPDATE_PROPERTIES]
        assert all(
            Action.DATA_PRODUCT__MANAGE_MACHINE_USERS in owner for owner in owners
        )
