import pytest
from fastapi.testclient import TestClient

from app.authorization.casbin.rules import ResourceRole
from app.authorization.roles.schema import Role, Scope
from app.core.authz.actions import AuthorizationAction
from app.data_products.model import DataProductVisibility
from app.settings import settings
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    GlobalRoleAssignmentFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import holds, rules_out_of_step

ENDPOINT = "/api/v2/authz/roles"
BECOME_ADMIN = int(AuthorizationAction.GLOBAL__BECOME_ADMIN)


def _configurator() -> None:
    me = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(
        scope=Scope.GLOBAL,
        permissions=[AuthorizationAction.GLOBAL__UPDATE_CONFIGURATION],
    )
    GlobalRoleAssignmentFactory(identity_id=me.id, role_id=role.id)


def _become_admin_role() -> dict:
    return {
        "name": "eligible",
        "scope": Scope.GLOBAL,
        "description": "",
        "permissions": [BECOME_ADMIN],
    }


class TestRolesRouter:
    test_role = {
        "name": "test",
        "scope": "dataset",
        "description": "test description",
        "permissions": [AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
    }

    def test_get_roles(self, client: TestClient):
        response = client.get(f"{ENDPOINT}/global")

        assert response.status_code == 200
        data = response.json()
        assert [role["name"] for role in data["roles"]] == ["Everyone"]

    @pytest.mark.usefixtures("admin")
    def test_create_role(self, client: TestClient):
        response = client.post(
            ENDPOINT,
            json={
                "name": self.test_role["name"],
                "scope": self.test_role["scope"],
                "description": self.test_role["description"],
                "permissions": self.test_role["permissions"],
            },
        )
        assert response.status_code == 200

        data = response.json()
        assert data["name"] == self.test_role["name"]
        assert data["scope"] == self.test_role["scope"]
        assert data["description"] == self.test_role["description"]
        assert len(data["permissions"]) == 2
        assert AuthorizationAction.HIDDEN__OUTPUT_PORT__READ in data["permissions"]
        for permission in self.test_role["permissions"]:
            assert permission in data["permissions"]

    @pytest.mark.usefixtures("admin")
    def test_create_data_product_role_adds_read_permission(self, client: TestClient):
        response = client.post(
            ENDPOINT,
            json={
                "name": "data product role",
                "scope": Scope.DATA_PRODUCT,
                "description": "data product role description",
                "permissions": [
                    int(AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES)
                ],
            },
        )
        assert response.status_code == 200, response.text

        data = response.json()
        assert data["scope"] == Scope.DATA_PRODUCT
        assert data["permissions"] == sorted(
            [
                int(AuthorizationAction.HIDDEN__DATA_PRODUCT__READ),
                int(AuthorizationAction.HIDDEN__OUTPUT_PORT__READ),
                int(AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES),
            ]
        )

    @pytest.mark.usefixtures("admin")
    def test_update_role_old(self, client: TestClient):
        role: Role = RoleFactory()
        response = client.put(
            f"{ENDPOINT}/{role.id}",
            json={
                "permissions": [101, 102],
                "description": "updated_description",
            },
        )
        assert response.status_code == 200, response.text

    @pytest.mark.usefixtures("admin")
    def test_update_data_product_role_adds_read_permission(self, client: TestClient):
        role: Role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[int(AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES)],
        )
        response = client.put(
            f"{ENDPOINT}/{role.id}",
            json={
                "permissions": [
                    int(AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES),
                    int(AuthorizationAction.DATA_PRODUCT__UPDATE_SETTINGS),
                ],
                "description": "updated_description",
            },
        )
        assert response.status_code == 200, response.text

        data = response.json()
        assert data["id"] == str(role.id)
        assert data["scope"] == role.scope
        assert data["description"] == "updated_description"
        assert data["permissions"] == sorted(
            [
                int(AuthorizationAction.HIDDEN__DATA_PRODUCT__READ),
                int(AuthorizationAction.HIDDEN__OUTPUT_PORT__READ),
                int(AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES),
                int(AuthorizationAction.DATA_PRODUCT__UPDATE_SETTINGS),
            ]
        )

    @pytest.mark.usefixtures("admin")
    def test_update_role(self, client: TestClient):
        role: Role = RoleFactory(scope=Scope.GLOBAL)
        response = client.put(
            f"{ENDPOINT}/{role.id}",
            json={
                "permissions": [101, 102],
                "description": "updated_description",
            },
        )
        assert response.status_code == 200, response.text

        data = response.json()
        assert data["id"] == str(role.id)
        assert data["name"] == role.name
        assert data["scope"] == role.scope
        assert data["description"] == "updated_description"
        assert data["permissions"] == [101, 102]

    @pytest.mark.usefixtures("admin")
    def test_update_role__ignores_null_permissions(self, client: TestClient):
        role: Role = RoleFactory(scope=Scope.GLOBAL)

        response = client.put(
            f"{ENDPOINT}/{role.id}",
            json={"permissions": None, "description": "updated_description"},
        )

        assert response.status_code == 200, response.text
        assert response.json()["permissions"] == sorted(role.permissions)

    def test_create_role__non_admin_cannot_grant_become_admin(self, client: TestClient):
        _configurator()

        response = client.post(ENDPOINT, json=_become_admin_role())

        assert response.status_code == 403, response.text

    @pytest.mark.usefixtures("admin")
    def test_create_role__admin_can_grant_become_admin(self, client: TestClient):
        response = client.post(ENDPOINT, json=_become_admin_role())

        assert response.status_code == 200, response.text
        assert BECOME_ADMIN in response.json()["permissions"]

    @pytest.mark.usefixtures("admin")
    def test_create_role__rejects_become_admin_outside_global_scope(
        self, client: TestClient
    ):
        response = client.post(
            ENDPOINT, json={**_become_admin_role(), "scope": Scope.DATA_PRODUCT}
        )

        assert response.status_code == 400, response.text

    @pytest.mark.usefixtures("admin")
    @pytest.mark.parametrize(
        "permissions",
        [
            [AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES],
            [AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
            [AuthorizationAction.GLOBAL__CREATE_USER],
        ],
    )
    def test_create_role__domain_role_holds_domain_actions_only(
        self, client: TestClient, permissions
    ):
        role = {
            "name": "domain",
            "scope": Scope.DOMAIN,
            "description": "",
            "permissions": [AuthorizationAction.DOMAIN__CREATE_USER],
        }
        assert client.post(ENDPOINT, json=role).status_code == 200

        response = client.post(
            ENDPOINT,
            json={
                **role,
                "name": "mixed",
                "permissions": [*role["permissions"], *permissions],
            },
        )

        assert response.status_code == 400, response.text

    @pytest.mark.usefixtures("admin")
    def test_update_role__domain_role_holds_domain_actions_only(
        self, client: TestClient
    ):
        role = RoleFactory(scope=Scope.DOMAIN, permissions=[])

        response = client.put(
            f"{ENDPOINT}/{role.id}",
            json={"permissions": [AuthorizationAction.DATA_PRODUCT__DELETE]},
        )

        assert response.status_code == 400, response.text

    def test_update_role__non_admin_cannot_add_become_admin(self, client: TestClient):
        _configurator()
        role = RoleFactory(scope=Scope.GLOBAL, permissions=[101])

        response = client.put(
            f"{ENDPOINT}/{role.id}", json={"permissions": [101, BECOME_ADMIN]}
        )

        assert response.status_code == 403, response.text

    def test_update_role__non_admin_cannot_change_privileged_role(
        self, client: TestClient
    ):
        _configurator()
        role = RoleFactory(scope=Scope.GLOBAL, permissions=[BECOME_ADMIN])

        response = client.put(f"{ENDPOINT}/{role.id}", json={"description": "x"})

        assert response.status_code == 403, response.text

    def test_delete_role__non_admin_cannot_delete_privileged_role(
        self, client: TestClient
    ):
        _configurator()
        role = RoleFactory(scope=Scope.GLOBAL, permissions=[BECOME_ADMIN])

        response = client.delete(f"{ENDPOINT}/{role.id}")

        assert response.status_code == 403, response.text

    @pytest.mark.usefixtures("admin")
    def test_delete_role__drops_its_permissions(self, client, session):
        role = RoleFactory(
            scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__CREATE_USER]
        )

        response = client.delete(f"{ENDPOINT}/{role.id}")

        assert response.status_code == 200, response.text
        assert not rules_out_of_step(session)

    @pytest.mark.usefixtures("admin")
    def test_delete_role__refuses_a_role_that_is_still_assigned(self, client, session):
        role = RoleFactory(scope=Scope.DATA_PRODUCT)
        user = UserFactory()
        data_product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id, identity_id=user.id, role_id=role.id
        )

        response = client.delete(f"{ENDPOINT}/{role.id}")

        assert response.status_code == 409, response.text
        assert holds(ResourceRole(user.id, role.id, data_product.id))
        assert not rules_out_of_step(session)

    @pytest.mark.usefixtures("admin")
    def test_delete_role(self, client: TestClient):
        role: Role = RoleFactory(scope=Scope.DATASET)
        response = client.get(f"{ENDPOINT}/{role.scope}")
        assert response.status_code == 200
        roles_before = len(response.json()["roles"])

        response = client.delete(f"{ENDPOINT}/{role.id}")
        assert response.status_code == 200

        response = client.get(f"{ENDPOINT}/{role.scope}")
        assert response.status_code == 200
        assert roles_before - len(response.json()["roles"]) == 1
