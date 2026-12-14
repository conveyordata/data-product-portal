from uuid import uuid4

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.authorization.casbin.rules import DomainRole
from app.authorization.roles.schema import Scope
from app.configuration.domains.status import DomainStatus
from app.core.authz import Action
from app.identities.type import IdentityType
from app.settings import settings
from tests.factories import (
    DomainFactory,
    DomainRoleAssignmentFactory,
    GroupFactory,
    MachineUserFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import holds
from tests.webhook_util import assert_event_in_queue

ENDPOINT = "/api/v2/authz/role_assignments/domain"
EVENT = "domain_role_assignment.event"


def _me_with(*permissions: Action, domain=None):
    domain = domain or DomainFactory()
    me = UserFactory(external_id=settings.DEFAULT_USERNAME)
    DomainRoleAssignmentFactory(
        identity_id=me.id,
        domain_id=domain.id,
        role_id=RoleFactory(scope=Scope.DOMAIN, permissions=list(permissions)).id,
    )
    return domain


class TestDomainRoleAssignmentsRouter:
    @pytest.mark.parametrize(
        "identity_factory", [UserFactory, GroupFactory, MachineUserFactory]
    )
    def test_create_assignment__identity(self, client: TestClient, identity_factory):
        domain = _me_with(Action.DOMAIN__CREATE_USER)
        identity = identity_factory()
        role = RoleFactory(scope=Scope.DOMAIN)

        response = client.post(
            ENDPOINT,
            json={
                "domain_id": str(domain.id),
                "identity_id": str(identity.id),
                "role_id": str(role.id),
            },
        )

        assert response.status_code == status.HTTP_200_OK, response.text
        assignment = response.json()
        assert assignment["domain"]["id"] == str(domain.id)
        assert assignment["identity"]["id"] == str(identity.id)
        assert assignment["role"]["id"] == str(role.id)
        assert holds(DomainRole(str(identity.id), str(role.id), str(domain.id)))

    @pytest.mark.parametrize(
        "spelling", [lambda id_: str(id_).upper(), lambda id_: id_.hex]
    )
    def test_create_assignment__non_canonical_domain_id(
        self, client: TestClient, spelling
    ):
        domain = _me_with(Action.DOMAIN__CREATE_USER)

        response = client.post(
            ENDPOINT,
            json={
                "domain_id": spelling(domain.id),
                "identity_id": str(UserFactory().id),
                "role_id": str(RoleFactory(scope=Scope.DOMAIN).id),
            },
        )

        assert response.status_code == status.HTTP_200_OK, response.text
        assert response.json()["domain"]["id"] == str(domain.id)

    def test_create_assignment__domain_pending_deletion(self, client: TestClient):
        domain = _me_with(
            Action.DOMAIN__CREATE_USER,
            domain=DomainFactory(status=DomainStatus.DELETING, finalizers=["x"]),
        )

        response = client.post(
            ENDPOINT,
            json={
                "domain_id": str(domain.id),
                "identity_id": str(UserFactory().id),
                "role_id": str(RoleFactory(scope=Scope.DOMAIN).id),
            },
        )

        assert response.status_code == status.HTTP_409_CONFLICT, response.text

    @pytest.mark.parametrize("method", ["put", "delete"])
    def test_assignment__non_uuid_id(self, client: TestClient, method):
        _me_with(Action.DOMAIN__UPDATE_USER, Action.DOMAIN__DELETE_USER)

        response = client.request(
            method.upper(), f"{ENDPOINT}/abc", json={"role_id": str(uuid4())}
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT, (
            response.text
        )

    def test_create_assignment__generates_webhook_v2_event(
        self, client: TestClient, capture_events
    ):
        domain = _me_with(Action.DOMAIN__CREATE_USER)
        response = client.post(
            ENDPOINT,
            json={
                "domain_id": str(domain.id),
                "identity_id": str(UserFactory().id),
                "role_id": str(RoleFactory(scope=Scope.DOMAIN).id),
            },
        )
        assert response.status_code == status.HTTP_200_OK, response.text
        assert_event_in_queue(EVENT, capture_events)

    def test_create_assignment__no_right_on_this_domain(self, client: TestClient):
        _me_with(Action.DOMAIN__CREATE_USER)
        other = DomainFactory()

        response = client.post(
            ENDPOINT,
            json={
                "domain_id": str(other.id),
                "identity_id": str(UserFactory().id),
                "role_id": str(RoleFactory(scope=Scope.DOMAIN).id),
            },
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_create_assignment__role_of_other_scope(self, client: TestClient):
        domain = _me_with(Action.DOMAIN__CREATE_USER)

        response = client.post(
            ENDPOINT,
            json={
                "domain_id": str(domain.id),
                "identity_id": str(UserFactory().id),
                "role_id": str(RoleFactory(scope=Scope.DATA_PRODUCT).id),
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_assignment__twice(self, client: TestClient):
        domain = _me_with(Action.DOMAIN__CREATE_USER)
        body = {
            "domain_id": str(domain.id),
            "identity_id": str(UserFactory().id),
            "role_id": str(RoleFactory(scope=Scope.DOMAIN).id),
        }

        assert client.post(ENDPOINT, json=body).status_code == status.HTTP_200_OK
        response = client.post(ENDPOINT, json=body)

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @pytest.mark.parametrize(
        "identity_factory", [UserFactory, GroupFactory, MachineUserFactory]
    )
    def test_create_assignment__owner_requires_user(
        self, client: TestClient, identity_factory
    ):
        domain = _me_with(Action.DOMAIN__CREATE_USER)
        identity = identity_factory()

        response = client.post(
            ENDPOINT,
            json={
                "domain_id": str(domain.id),
                "identity_id": str(identity.id),
                "role_id": str(RoleFactory.domain_owner().id),
            },
        )

        if identity.type == IdentityType.USER:
            assert response.status_code == status.HTTP_200_OK, response.text
        else:
            assert response.status_code == status.HTTP_400_BAD_REQUEST
            assert response.json()["detail"] == "Only users can be Domain owners"

    def test_create_assignment__as_domain_owner(self, client: TestClient):
        domain = DomainFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        DomainRoleAssignmentFactory(
            identity_id=me.id,
            domain_id=domain.id,
            role_id=RoleFactory.domain_owner().id,
        )

        response = client.post(
            ENDPOINT,
            json={
                "domain_id": str(domain.id),
                "identity_id": str(UserFactory().id),
                "role_id": str(RoleFactory(scope=Scope.DOMAIN).id),
            },
        )

        assert response.status_code == status.HTTP_200_OK, response.text

    def test_list_assignments(self, client: TestClient):
        domain = DomainFactory()
        user = UserFactory()
        role = RoleFactory(scope=Scope.DOMAIN)
        assignment = DomainRoleAssignmentFactory(
            domain_id=domain.id, identity_id=user.id, role_id=role.id
        )
        DomainRoleAssignmentFactory(
            domain_id=DomainFactory().id, identity_id=UserFactory().id, role_id=role.id
        )

        for params in (
            {"domain_id": str(domain.id)},
            {"identity_id": str(user.id)},
        ):
            response = client.get(ENDPOINT, params=params)
            assert response.status_code == status.HTTP_200_OK
            assert [a["id"] for a in response.json()["role_assignments"]] == [
                str(assignment.id)
            ]
        response = client.get(ENDPOINT, params={"role_id": str(role.id)})
        assert len(response.json()["role_assignments"]) == 2

    def test_modify_assignment(self, client: TestClient, capture_events):
        domain = _me_with(Action.DOMAIN__UPDATE_USER)
        user = UserFactory()
        assignment = DomainRoleAssignmentFactory(
            domain_id=domain.id,
            identity_id=user.id,
            role_id=RoleFactory(scope=Scope.DOMAIN).id,
        )
        new_role = RoleFactory(scope=Scope.DOMAIN)

        response = client.put(
            f"{ENDPOINT}/{assignment.id}", json={"role_id": str(new_role.id)}
        )

        assert response.status_code == status.HTTP_200_OK, response.text
        assert response.json()["role"]["id"] == str(new_role.id)
        assert holds(DomainRole(str(user.id), str(new_role.id), str(domain.id)))
        assert not holds(
            DomainRole(str(user.id), str(assignment.role_id), str(domain.id))
        )
        assert_event_in_queue(EVENT, capture_events)

    def test_modify_assignment__domain_pending_deletion(self, client: TestClient):
        domain = _me_with(
            Action.DOMAIN__UPDATE_USER,
            domain=DomainFactory(status=DomainStatus.DELETING, finalizers=["x"]),
        )
        assignment = DomainRoleAssignmentFactory(
            domain_id=domain.id,
            identity_id=UserFactory().id,
            role_id=RoleFactory(scope=Scope.DOMAIN).id,
        )

        response = client.put(
            f"{ENDPOINT}/{assignment.id}",
            json={"role_id": str(RoleFactory(scope=Scope.DOMAIN).id)},
        )

        assert response.status_code == status.HTTP_409_CONFLICT, response.text

    def test_modify_assignment__role_of_other_scope(self, client: TestClient):
        domain = _me_with(Action.DOMAIN__UPDATE_USER)
        assignment = DomainRoleAssignmentFactory(
            domain_id=domain.id,
            identity_id=UserFactory().id,
            role_id=RoleFactory(scope=Scope.DOMAIN).id,
        )

        response = client.put(
            f"{ENDPOINT}/{assignment.id}",
            json={"role_id": str(RoleFactory(scope=Scope.GLOBAL).id)},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_modify_assignment__no_right(self, client: TestClient):
        _me_with(Action.DOMAIN__UPDATE_USER)
        assignment = DomainRoleAssignmentFactory(
            domain_id=DomainFactory().id,
            identity_id=UserFactory().id,
            role_id=RoleFactory(scope=Scope.DOMAIN).id,
        )

        response = client.put(
            f"{ENDPOINT}/{assignment.id}",
            json={"role_id": str(RoleFactory(scope=Scope.DOMAIN).id)},
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_delete_assignment(self, client: TestClient, capture_events):
        domain = _me_with(Action.DOMAIN__DELETE_USER)
        user = UserFactory()
        assignment = DomainRoleAssignmentFactory(
            domain_id=domain.id,
            identity_id=user.id,
            role_id=RoleFactory(scope=Scope.DOMAIN).id,
        )

        response = client.delete(f"{ENDPOINT}/{assignment.id}")

        assert response.status_code == status.HTTP_200_OK, response.text
        assert response.json() == {
            "id": str(assignment.id),
            "domain_id": str(domain.id),
        }
        assert not holds(
            DomainRole(str(user.id), str(assignment.role_id), str(domain.id))
        )
        assert client.get(ENDPOINT, params={"identity_id": str(user.id)}).json() == {
            "role_assignments": []
        }
        assert_event_in_queue(EVENT, capture_events)

    def test_delete_assignment__no_right(self, client: TestClient):
        _me_with(Action.DOMAIN__DELETE_USER)
        assignment = DomainRoleAssignmentFactory(
            domain_id=DomainFactory().id,
            identity_id=UserFactory().id,
            role_id=RoleFactory(scope=Scope.DOMAIN).id,
        )

        response = client.delete(f"{ENDPOINT}/{assignment.id}")

        assert response.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.parametrize("method", ["put", "delete"])
    def test_modify_or_delete_assignment__last_owner(self, client: TestClient, method):
        domain = _me_with(Action.DOMAIN__UPDATE_USER, Action.DOMAIN__DELETE_USER)
        owner = DomainRoleAssignmentFactory(
            domain_id=domain.id,
            identity_id=UserFactory().id,
            role_id=RoleFactory.domain_owner().id,
        )

        response = client.request(
            method,
            f"{ENDPOINT}/{owner.id}",
            json={"role_id": str(RoleFactory(scope=Scope.DOMAIN).id)}
            if method == "put"
            else None,
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST, response.text
        assert response.json()["detail"] == "A Domain must keep at least one Owner"

    @pytest.mark.parametrize("method", ["put", "delete"])
    def test_modify_or_delete_assignment__other_owner_remains(
        self, client: TestClient, method
    ):
        domain = _me_with(Action.DOMAIN__UPDATE_USER, Action.DOMAIN__DELETE_USER)
        owner, _ = (
            DomainRoleAssignmentFactory(
                domain_id=domain.id,
                identity_id=UserFactory().id,
                role_id=RoleFactory.domain_owner().id,
            )
            for _ in range(2)
        )

        response = client.request(
            method,
            f"{ENDPOINT}/{owner.id}",
            json={"role_id": str(RoleFactory(scope=Scope.DOMAIN).id)}
            if method == "put"
            else None,
        )

        assert response.status_code == status.HTTP_200_OK, response.text

    @pytest.mark.usefixtures("admin")
    @pytest.mark.parametrize("method", ["put", "delete"])
    def test_modify_or_delete_assignment__unknown_id_returns_not_found(
        self, client: TestClient, method
    ):
        response = client.request(
            method,
            f"{ENDPOINT}/{uuid4()}",
            json={"role_id": str(RoleFactory(scope=Scope.DOMAIN).id)}
            if method == "put"
            else None,
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND, response.text
