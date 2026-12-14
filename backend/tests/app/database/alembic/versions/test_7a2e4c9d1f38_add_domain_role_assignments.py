from uuid import uuid4

import pytest
from sqlalchemy import column, insert, select, table

from app.core.authz.actions import AuthorizationAction as Action
from tests import engine
from tests.migration_util import before_migration

REVISION = "7a2e4c9d1f38"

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


def test_upgrade__keeps_only_domain_actions_on_domain_roles():
    domain_role, product_role = uuid4(), uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(
            insert(roles),
            [
                {
                    "id": domain_role,
                    "name": "mixed",
                    "scope": "domain",
                    "prototype": 0,
                    "description": "",
                    "permissions": [301, 201, 102, 401],
                },
                {
                    "id": product_role,
                    "name": "product",
                    "scope": "data_product",
                    "prototype": 0,
                    "description": "",
                    "permissions": [301],
                },
            ],
        )

    with engine.begin() as connection:
        permissions = dict(
            connection.execute(select(roles.c.id, roles.c.permissions)).all()
        )
        owners = connection.execute(
            select(roles.c.permissions).where(
                roles.c.scope == "domain", roles.c.prototype == 2
            )
        ).scalars()
        assert permissions[domain_role] == [
            Action.DOMAIN__CREATE_USER,
            Action.DOMAIN__CREATE_DATA_PRODUCT,
        ]
        assert permissions[product_role] == [Action.DATA_PRODUCT__UPDATE_PROPERTIES]
        assert list(owners) == [
            [
                Action.DOMAIN__CREATE_USER,
                Action.DOMAIN__UPDATE_USER,
                Action.DOMAIN__DELETE_USER,
                Action.DOMAIN__CREATE_DATA_PRODUCT,
                Action.DOMAIN__CREATE_EXPLORATION,
            ]
        ]


def test_upgrade__renames_custom_domain_owner_role():
    custom_owner = uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(
            insert(roles),
            {
                "id": custom_owner,
                "name": "Owner",
                "scope": "domain",
                "prototype": 0,
                "description": "",
                "permissions": [201],
            },
        )

    with engine.begin() as connection:
        rows = dict(
            connection.execute(
                select(roles.c.id, roles.c.name).where(roles.c.scope == "domain")
            ).all()
        )
        assert rows.pop(custom_owner) == f"Owner ({custom_owner})"
        assert list(rows.values()) == ["Owner"]


def test_downgrade__restores_custom_domain_owner_role_name():
    custom_owner = uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(
            insert(roles),
            {
                "id": custom_owner,
                "name": "Owner",
                "scope": "domain",
                "prototype": 0,
                "description": "",
                "permissions": [201],
            },
        )

    with before_migration(REVISION), engine.begin() as connection:
        rows = connection.execute(
            select(roles.c.id, roles.c.name).where(roles.c.scope == "domain")
        ).all()

    assert [tuple(row) for row in rows] == [(custom_owner, "Owner")]
