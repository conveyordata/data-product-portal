import hashlib
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.authorization.casbin.rules import ResourceRole
from app.authorization.roles.schema import Scope
from app.core.authz.actions import AuthorizationAction
from app.machine_users.model import MachineUser
from app.settings import settings
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    MachineUserFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import commit, holds

DATA_PRODUCTS = "/api/v2/data_products"
TOKEN_HEADER = "x-machine-key"


def endpoint(data_product_id) -> str:
    return f"{DATA_PRODUCTS}/{data_product_id}/machine-users"


def create_machine_user(client, data_product_id) -> tuple[str, str]:
    response = client.post(endpoint(data_product_id), json={"display_name": "CI"})
    assert response.status_code == 200, response.text
    body = response.json()
    return body["id"], body["token"]


def as_machine_user(token: str) -> dict[str, str]:
    return {TOKEN_HEADER: token}


def grant_owner(machine_user_id, data_product_id) -> None:
    DataProductRoleAssignmentFactory(
        identity_id=machine_user_id,
        data_product_id=data_product_id,
        role=RoleFactory.data_product_owner(),
    )


@pytest.fixture
def scoped(client, admin):
    data_product = DataProductFactory()
    machine_user_id, token = create_machine_user(client, data_product.id)
    grant_owner(machine_user_id, data_product.id)
    return data_product, machine_user_id, token


class TestCreateScopedMachineUser:
    def test_create__returns_token_once_and_stores_only_its_hash(
        self, client, admin, session
    ):
        data_product = DataProductFactory()

        machine_user_id, token = create_machine_user(client, data_product.id)

        machine_user = session.get(MachineUser, machine_user_id)
        assert machine_user.data_product_id == data_product.id
        assert machine_user.token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert token not in {machine_user.token_hash, machine_user.external_id}
        listed = client.get(endpoint(data_product.id)).json()["machine_users"]
        assert listed == [
            {
                "id": machine_user_id,
                "external_id": machine_user.external_id,
                "display_name": "CI",
                "data_product_id": str(data_product.id),
                "has_token": True,
            }
        ]
        assert token not in str(listed)

    def test_create__tokens_are_unique(self, client, admin):
        data_product = DataProductFactory()

        _, first = create_machine_user(client, data_product.id)
        _, second = create_machine_user(client, data_product.id)

        assert first != second

    def test_create__unknown_data_product_returns_404(self, client, admin):
        response = client.post(endpoint(uuid4()), json={"display_name": "CI"})

        assert response.status_code == 404

    def test_create__empty_display_name_returns_422(self, client, admin):
        response = client.post(
            endpoint(DataProductFactory().id), json={"display_name": ""}
        )

        assert response.status_code == 422

    def test_create__role_holder_with_action_is_allowed(self, client):
        data_product = DataProductFactory()
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[AuthorizationAction.DATA_PRODUCT__MANAGE_MACHINE_USERS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, data_product_id=data_product.id, role=role
        )

        response = client.post(endpoint(data_product.id), json={"display_name": "CI"})

        assert response.status_code == 200

    def test_create__role_without_action_is_denied(self, client):
        data_product = DataProductFactory()
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, data_product_id=data_product.id, role=role
        )

        response = client.post(endpoint(data_product.id), json={"display_name": "CI"})

        assert response.status_code == 403

    def test_create__role_on_another_data_product_is_denied(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            data_product_id=DataProductFactory().id,
            role=RoleFactory.data_product_owner(),
        )

        response = client.post(
            endpoint(DataProductFactory().id), json={"display_name": "CI"}
        )

        assert response.status_code == 403

    def test_default_owner_role__holds_the_action(self):
        assert (
            AuthorizationAction.DATA_PRODUCT__MANAGE_MACHINE_USERS
            in RoleFactory.data_product_owner().permissions
        )


class TestTokenAuthentication:
    def test_token__authorizes_requests_on_the_scoped_data_product(
        self, client, scoped
    ):
        data_product, _, token = scoped

        response = client.get(
            f"{DATA_PRODUCTS}/{data_product.id}", headers=as_machine_user(token)
        )

        assert response.status_code == 200

    def test_token__authorizes_requests_on_its_output_ports(self, client, scoped):
        data_product, _, token = scoped
        output_port = OutputPortFactory(data_product=data_product)

        response = client.get(
            f"{DATA_PRODUCTS}/{output_port.data_product_id}/output_ports/{output_port.id}",
            headers=as_machine_user(token),
        )

        assert response.status_code == 200

    def test_token__denied_on_another_data_product(self, client, scoped):
        _, _, token = scoped
        other = DataProductFactory()

        response = client.get(
            f"{DATA_PRODUCTS}/{other.id}", headers=as_machine_user(token)
        )

        assert response.status_code == 403

    def test_token__denied_on_output_port_of_another_data_product(self, client, scoped):
        _, _, token = scoped
        output_port = OutputPortFactory(data_product=DataProductFactory())

        response = client.get(
            f"{DATA_PRODUCTS}/{output_port.data_product_id}/output_ports/{output_port.id}",
            headers=as_machine_user(token),
        )

        assert response.status_code == 403

    def test_token__denied_outside_the_scope_even_with_a_role_there(
        self, client, scoped
    ):
        _, machine_user_id, token = scoped
        other = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=machine_user_id,
            data_product_id=other.id,
            role=RoleFactory.data_product_owner(),
        )

        response = client.get(
            f"{DATA_PRODUCTS}/{other.id}", headers=as_machine_user(token)
        )

        assert response.status_code == 403

    @pytest.mark.parametrize(
        "path", ["/api/v2/data_products", "/api/v2/machine-users", "/api/v2/users"]
    )
    def test_token__denied_on_routes_without_an_authorization_check(
        self, client, scoped, path
    ):
        _, _, token = scoped

        response = client.get(path, headers=as_machine_user(token))

        assert response.status_code == 403

    def test_token__without_role_gets_no_permissions_beyond_what_everyone_has(
        self, client, admin
    ):
        data_product = DataProductFactory()
        _, token = create_machine_user(client, data_product.id)

        response = client.post(
            endpoint(data_product.id),
            json={"display_name": "Other"},
            headers=as_machine_user(token),
        )

        assert response.status_code == 403

    def test_unknown_token__returns_401(self, client, scoped):
        data_product, _, _ = scoped

        response = client.get(
            f"{DATA_PRODUCTS}/{data_product.id}", headers=as_machine_user("nope")
        )

        assert response.status_code == 401

    def test_global_api_key__is_not_a_machine_token(self, client, scoped, monkeypatch):
        data_product, _, _ = scoped
        monkeypatch.setenv("PORTAL_API_KEY", "global-key")

        response = client.get(
            f"{DATA_PRODUCTS}/{data_product.id}",
            headers=as_machine_user("global-key"),
        )

        assert response.status_code == 401

    def test_unscoped_machine_user__has_no_token_access(self, client):
        MachineUserFactory(external_id="plain")

        response = client.get(
            f"{DATA_PRODUCTS}/{DataProductFactory().id}",
            headers=as_machine_user("plain"),
        )

        assert response.status_code == 401


class TestRotateToken:
    def test_rotate__invalidates_old_token_and_returns_new_one(self, client, scoped):
        data_product, machine_user_id, old = scoped

        response = client.post(f"{endpoint(data_product.id)}/{machine_user_id}/rotate")

        assert response.status_code == 200
        new = response.json()["token"]
        assert new != old
        path = f"{DATA_PRODUCTS}/{data_product.id}"
        assert client.get(path, headers=as_machine_user(old)).status_code == 401
        assert client.get(path, headers=as_machine_user(new)).status_code == 200

    def test_rotate__revoked_machine_user_gets_a_working_token(self, client, scoped):
        data_product, machine_user_id, _ = scoped
        client.post(f"{endpoint(data_product.id)}/{machine_user_id}/revoke")

        token = client.post(
            f"{endpoint(data_product.id)}/{machine_user_id}/rotate"
        ).json()["token"]

        response = client.get(
            f"{DATA_PRODUCTS}/{data_product.id}", headers=as_machine_user(token)
        )
        assert response.status_code == 200

    def test_rotate__machine_user_of_another_data_product_returns_404(
        self, client, scoped
    ):
        _, machine_user_id, _ = scoped

        response = client.post(
            f"{endpoint(DataProductFactory().id)}/{machine_user_id}/rotate"
        )

        assert response.status_code == 404

    def test_rotate__unscoped_machine_user_returns_404(self, client, admin):
        machine_user = MachineUserFactory()

        response = client.post(
            f"{endpoint(DataProductFactory().id)}/{machine_user.id}/rotate"
        )

        assert response.status_code == 404

    def test_rotate__without_permission_is_denied(self, client):
        data_product = DataProductFactory()
        machine_user = MachineUserFactory(data_product_id=data_product.id)

        response = client.post(f"{endpoint(data_product.id)}/{machine_user.id}/rotate")

        assert response.status_code == 403


class TestRevokeToken:
    def test_revoke__rejects_requests_using_the_token(self, client, scoped, session):
        data_product, machine_user_id, token = scoped

        response = client.post(f"{endpoint(data_product.id)}/{machine_user_id}/revoke")

        assert response.status_code == 204
        assert (
            client.get(
                f"{DATA_PRODUCTS}/{data_product.id}", headers=as_machine_user(token)
            ).status_code
            == 401
        )
        assert session.get(MachineUser, machine_user_id).token_hash is None
        listed = client.get(endpoint(data_product.id)).json()["machine_users"]
        assert listed[0]["has_token"] is False

    def test_revoke__without_permission_is_denied(self, client):
        data_product = DataProductFactory()
        machine_user = MachineUserFactory(data_product_id=data_product.id)

        response = client.post(f"{endpoint(data_product.id)}/{machine_user.id}/revoke")

        assert response.status_code == 403

    def test_revoke__machine_user_of_another_data_product_returns_404(
        self, client, scoped
    ):
        _, machine_user_id, _ = scoped

        response = client.post(
            f"{endpoint(DataProductFactory().id)}/{machine_user_id}/revoke"
        )

        assert response.status_code == 404


class TestDeleteScopedMachineUser:
    def test_delete__removes_machine_user_and_its_rules(self, client, scoped, session):
        data_product, machine_user_id, token = scoped
        commit(session)
        rule = ResourceRole(
            identity=machine_user_id,
            role=str(RoleFactory.data_product_owner().id),
            resource=str(data_product.id),
        )
        assert holds(rule)

        response = client.delete(f"{endpoint(data_product.id)}/{machine_user_id}")
        commit(session)

        assert response.status_code == 204
        assert session.get(MachineUser, machine_user_id) is None
        assert not holds(rule)
        assert (
            client.get(
                f"{DATA_PRODUCTS}/{data_product.id}", headers=as_machine_user(token)
            ).status_code
            == 401
        )

    def test_delete__without_permission_is_denied(self, client):
        data_product = DataProductFactory()
        machine_user = MachineUserFactory(data_product_id=data_product.id)

        response = client.delete(f"{endpoint(data_product.id)}/{machine_user.id}")

        assert response.status_code == 403

    def test_delete__machine_user_of_another_data_product_returns_404(
        self, client, scoped
    ):
        _, machine_user_id, _ = scoped

        response = client.delete(
            f"{endpoint(DataProductFactory().id)}/{machine_user_id}"
        )

        assert response.status_code == 404

    def test_delete_data_product__removes_its_scoped_machine_users(
        self, client, scoped, session
    ):
        data_product, machine_user_id, _ = scoped

        response = client.delete(f"{DATA_PRODUCTS}/{data_product.id}")

        assert response.status_code == 200
        assert (
            session.scalar(select(MachineUser).where(MachineUser.id == machine_user_id))
            is None
        )
