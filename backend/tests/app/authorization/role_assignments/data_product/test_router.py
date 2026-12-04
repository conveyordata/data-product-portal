from datetime import datetime, timezone
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.roles.schema import Role, Scope
from app.core.authz import Action
from app.identities.type import IdentityType
from app.settings import settings
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    GroupFactory,
    MachineUserFactory,
    RoleFactory,
    UserFactory,
)
from tests.factories.role_assignment_global import GlobalRoleAssignmentFactory
from tests.webhook_util import assert_event_in_queue

if TYPE_CHECKING:
    from app.authorization.role_assignments.data_product.schema import (
        DataProductRoleAssignment,
    )
    from app.data_products.model import DataProduct
    from app.users.schema import User

ENDPOINT = "/api/v2/authz/role_assignments/data_product"
IDENTITY_CASES = [
    pytest.param(UserFactory, IdentityType.USER, "email", id="user"),
    pytest.param(GroupFactory, IdentityType.GROUP, "display_name", id="group"),
    pytest.param(
        MachineUserFactory, IdentityType.MACHINE_USER, "display_name", id="machine_user"
    ),
]


class TestDataProductRoleAssignmentsRouter:
    @pytest.mark.parametrize(
        "identity_factory", [UserFactory, GroupFactory, MachineUserFactory]
    )
    @pytest.mark.parametrize("operation", ["create", "request", "modify", "approve"])
    def test_owner_assignment__requires_user(
        self, client: TestClient, identity_factory, operation
    ):
        data_product = DataProductFactory()
        actor = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authorization_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[
                Action.DATA_PRODUCT__CREATE_USER,
                Action.DATA_PRODUCT__UPDATE_USER,
                Action.DATA_PRODUCT__APPROVE_USER_REQUEST,
            ],
        )
        DataProductRoleAssignmentFactory(
            identity_id=actor.id,
            role_id=authorization_role.id,
            data_product_id=data_product.id,
        )
        request_role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.GLOBAL__REQUEST_DATAPRODUCT_ACCESS],
        )
        GlobalRoleAssignmentFactory(identity_id=actor.id, role_id=request_role.id)
        identity = identity_factory()
        owner_role = RoleFactory.data_product_owner()
        if operation in ("create", "request"):
            response = client.post(
                ENDPOINT if operation == "create" else f"{ENDPOINT}/request",
                json={
                    "data_product_id": str(data_product.id),
                    "identity_id": str(identity.id),
                    "role_id": str(owner_role.id),
                },
            )
        else:
            assignment = DataProductRoleAssignmentFactory(
                data_product_id=data_product.id,
                identity_id=identity.id,
                role_id=(
                    owner_role.id if operation == "approve" else authorization_role.id
                ),
                decision=DecisionStatus.PENDING,
            )
            response = (
                client.put(
                    f"{ENDPOINT}/{assignment.id}",
                    json={"role_id": str(owner_role.id)},
                )
                if operation == "modify"
                else client.post(
                    f"{ENDPOINT}/{assignment.id}/decide",
                    json={"decision": DecisionStatus.APPROVED},
                )
            )

        if identity.type == IdentityType.USER:
            assert response.status_code == status.HTTP_200_OK, response.text
            assert response.json()["role"]["id"] == str(owner_role.id)
        else:
            assert response.status_code == status.HTTP_400_BAD_REQUEST, response.text
            assert response.json()["detail"] == "Only users can be Data Product owners"
            assignments = client.get(
                ENDPOINT,
                params={"identity_id": str(identity.id)},
            ).json()["role_assignments"]
            if operation in ("create", "request"):
                assert assignments == []
            else:
                assert assignments[0]["decision"] == DecisionStatus.PENDING
                assert assignments[0]["role"]["id"] == str(assignment.role_id)

    @pytest.mark.parametrize(
        ("identity_factory", "identity_type", "detail_field"),
        IDENTITY_CASES,
    )
    def test_list_assignments__identity(
        self,
        client: TestClient,
        identity_factory,
        identity_type: IdentityType,
        detail_field: str,
    ):
        data_product: DataProduct = DataProductFactory()
        identity = identity_factory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)
        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=identity.id,
            role_id=role.id,
        )

        response = client.get(
            ENDPOINT,
            params={
                "data_product_id": str(data_product.id),
                "identity_id": str(identity.id),
            },
        )

        assert response.status_code == status.HTTP_200_OK
        assignments = response.json()["role_assignments"]
        assert len(assignments) == 1

        response_assignment = assignments[0]
        response_identity = response_assignment["identity"]

        assert response_assignment["id"] == str(assignment.id)
        assert response_assignment["data_product"]["id"] == str(data_product.id)
        assert response_identity["id"] == str(identity.id)
        assert response_identity["type"] == identity_type.value
        assert response_identity["external_id"] == identity.external_id
        assert response_identity[detail_field] == str(getattr(identity, detail_field))
        assert response_assignment["role"]["id"] == str(role.id)

    @pytest.mark.parametrize(
        ("identity_factory", "identity_type", "detail_field"),
        IDENTITY_CASES,
    )
    @pytest.mark.parametrize(
        "permissions",
        [
            [Action.DATA_PRODUCT__CREATE_USER],
            [
                Action.DATA_PRODUCT__CREATE_USER,
                Action.DATA_PRODUCT__APPROVE_USER_REQUEST,
            ],
        ],
    )
    @patch(
        "app.authorization.role_assignments.data_product.service.DataProductAuthAssignment"
    )
    def test_create_assignment__identity(
        self,
        mock_data_product_auth_assignment,
        permissions: list[Action],
        identity_factory,
        identity_type: IdentityType,
        detail_field: str,
        client: TestClient,
    ):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authorization_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=permissions,
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id,
            role_id=authorization_role.id,
            data_product_id=data_product.id,
        )
        identity = identity_factory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        response = client.post(
            ENDPOINT,
            json={
                "data_product_id": str(data_product.id),
                "identity_id": str(identity.id),
                "role_id": str(role.id),
            },
        )

        assert response.status_code == status.HTTP_200_OK
        assignment = response.json()
        response_identity = assignment["identity"]

        assert assignment["data_product"]["id"] == str(data_product.id)
        assert response_identity["id"] == str(identity.id)
        assert response_identity["type"] == identity_type.value
        assert response_identity["external_id"] == identity.external_id
        assert response_identity[detail_field] == str(getattr(identity, detail_field))
        assert assignment["role"]["id"] == str(role.id)

        if Action.DATA_PRODUCT__APPROVE_USER_REQUEST in permissions:
            mock_data_product_auth_assignment.assert_called_once()
            mock_data_product_auth_assignment.return_value.add.assert_called_once()
        else:
            mock_data_product_auth_assignment.assert_not_called()

    def test_create_assignment__conflicting_query_id(self, client: TestClient):
        allowed: DataProduct = DataProductFactory()
        target: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__CREATE_USER],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=allowed.id
        )

        response = client.post(
            f"{ENDPOINT}",
            params={"data_product_id": str(allowed.id)},
            json={
                "data_product_id": str(target.id),
                "user_id": str(UserFactory().id),
                "role_id": str(RoleFactory(scope=Scope.DATA_PRODUCT).id),
            },
        )
        assert response.status_code == 403

    def test_create_assignment__unresolvable_id_denied(self, client: TestClient):
        allowed: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__CREATE_USER],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=allowed.id
        )

        response = client.post(
            f"{ENDPOINT}",
            json={
                "data_product_id": 123,
                "user_id": str(UserFactory().id),
                "role_id": str(RoleFactory(scope=Scope.DATA_PRODUCT).id),
            },
        )
        assert response.status_code == 403

    @patch(
        "app.authorization.role_assignments.data_product.service.DataProductAuthAssignment"
    )
    def test_create_assignment_generates_webhook_v2_event(
        self, mock_auth, client, capture_events
    ):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__CREATE_USER],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        response = client.post(
            f"{ENDPOINT}",
            json={
                "data_product_id": str(data_product.id),
                "identity_id": str(user.id),
                "role_id": str(role.id),
            },
        )
        assert response.status_code == 200
        assert_event_in_queue("data_product_role_assignment.event", capture_events)

    def test_request_assignment(self, client: TestClient):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.GLOBAL__REQUEST_DATAPRODUCT_ACCESS],
        )
        GlobalRoleAssignmentFactory(identity_id=me.id, role_id=authz_role.id)
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        response = client.post(
            f"{ENDPOINT}/request",
            json={
                "identity_id": str(user.id),
                "role_id": str(role.id),
                "data_product_id": str(data_product.id),
            },
        )
        assert response.status_code == 200

        data = response.json()
        assert data["data_product"]["id"] == str(data_product.id)
        assert data["identity"]["id"] == str(user.id)
        assert data["role"]["id"] == str(role.id)

    def test_request_assignment_generates_webhook_v2_event(
        self, client, capture_events
    ):
        self.test_request_assignment(client)
        assert_event_in_queue("data_product_role_assignment.event", capture_events)

    @patch(
        "app.authorization.role_assignments.data_product.router.email.send_role_assignment_request_email"
    )
    def test_request_assignment_email_not_sent_when_requester_is_only_approver(
        self, mock_send_email, client: TestClient
    ):
        data_product: DataProduct = DataProductFactory()
        requester = UserFactory(external_id=settings.DEFAULT_USERNAME)
        request_role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.GLOBAL__REQUEST_DATAPRODUCT_ACCESS],
        )
        GlobalRoleAssignmentFactory(identity_id=requester.id, role_id=request_role.id)
        approver_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__APPROVE_USER_REQUEST],
        )
        DataProductRoleAssignmentFactory(
            identity_id=requester.id,
            role_id=approver_role.id,
            data_product_id=data_product.id,
        )
        requested_user: User = UserFactory()
        requested_role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        response = client.post(
            f"{ENDPOINT}/request",
            json={
                "identity_id": str(requested_user.id),
                "role_id": str(requested_role.id),
                "data_product_id": str(data_product.id),
            },
        )

        assert response.status_code == 200
        mock_send_email.assert_not_called()

    @patch(
        "app.authorization.role_assignments.data_product.router.email.send_role_assignment_request_email"
    )
    def test_request_assignment_email_excludes_requester_from_approvers(
        self, mock_send_email, client: TestClient
    ):
        data_product: DataProduct = DataProductFactory()
        requester = UserFactory(external_id=settings.DEFAULT_USERNAME)
        other_approver = UserFactory()
        request_role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.GLOBAL__REQUEST_DATAPRODUCT_ACCESS],
        )
        GlobalRoleAssignmentFactory(identity_id=requester.id, role_id=request_role.id)
        approver_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__APPROVE_USER_REQUEST],
        )
        for user in [requester, other_approver]:
            DataProductRoleAssignmentFactory(
                identity_id=user.id,
                role_id=approver_role.id,
                data_product_id=data_product.id,
            )
        requested_user: User = UserFactory()
        requested_role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        response = client.post(
            f"{ENDPOINT}/request",
            json={
                "identity_id": str(requested_user.id),
                "role_id": str(requested_role.id),
                "data_product_id": str(data_product.id),
            },
        )

        assert response.status_code == 200
        mock_send_email.assert_called_once()
        approvers = mock_send_email.call_args.args[2]
        assert {approver.id for approver in approvers} == {other_approver.id}
        assert requester.id not in {approver.id for approver in approvers}

    @patch(
        "app.authorization.role_assignments.data_product.router.email.send_role_assignment_request_email"
    )
    def test_create_assignment__emails_the_approvers_when_left_pending(
        self, mock_send_email, client: TestClient
    ):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        approver = UserFactory()
        for user, action in [
            (me, Action.DATA_PRODUCT__CREATE_USER),
            (approver, Action.DATA_PRODUCT__APPROVE_USER_REQUEST),
        ]:
            DataProductRoleAssignmentFactory(
                identity_id=user.id,
                role_id=RoleFactory(scope=Scope.DATA_PRODUCT, permissions=[action]).id,
                data_product_id=data_product.id,
            )

        response = client.post(
            ENDPOINT,
            json={
                "data_product_id": str(data_product.id),
                "identity_id": str(UserFactory().id),
                "role_id": str(RoleFactory(scope=Scope.DATA_PRODUCT).id),
            },
        )

        assert response.status_code == 200
        assert response.json()["decision"] == DecisionStatus.PENDING
        mock_send_email.assert_called_once()
        assert [user.id for user in mock_send_email.call_args.args[2]] == [approver.id]

    def test_request_assignment_no_right(
        self, client: TestClient, everyone_role_permissions
    ):
        data_product: DataProduct = DataProductFactory()
        UserFactory(external_id=settings.DEFAULT_USERNAME)

        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        with everyone_role_permissions(permissions=[]):
            response = client.post(
                f"{ENDPOINT}/request",
                json={
                    "identity_id": str(user.id),
                    "role_id": str(role.id),
                    "data_product_id": str(data_product.id),
                },
            )
        assert response.status_code == 403

    def test_delete_assignment(self, client: TestClient):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.DATA_PRODUCT__DELETE_USER],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)
        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role.id,
        )

        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        assert len(response.json()["role_assignments"]) == 2

        response = self.delete_data_product_role_assignment(client, assignment.id)
        assert response.status_code == 200

        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        assert len(response.json()["role_assignments"]) == 1

    def test_delete_assignment_generates_webhook_v2_event(self, client, capture_events):
        self.test_delete_assignment(client)
        assert_event_in_queue("data_product_role_assignment.event", capture_events)

    @pytest.mark.parametrize(
        "identity_factory", [UserFactory, GroupFactory, MachineUserFactory]
    )
    def test_delete_last_owner_assignment(self, client: TestClient, identity_factory):
        data_product: DataProduct = DataProductFactory()
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.DATA_PRODUCT__DELETE_USER],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        role = RoleFactory.data_product_owner()
        user_1, user_2 = UserFactory(), identity_factory()
        assignment_1 = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user_1.id,
            role_id=role.id,
        )
        assignment_2 = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user_2.id,
            role_id=role.id,
        )

        response = client.delete(f"{ENDPOINT}/{assignment_1.id}")
        assert response.status_code == status.HTTP_200_OK

        response = client.delete(f"{ENDPOINT}/{assignment_2.id}")
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert (
            response.json()["detail"]
            == "A data product must always be owned by at least one user"
        )

    @pytest.mark.parametrize(
        "identity_factory", [UserFactory, GroupFactory, MachineUserFactory]
    )
    @pytest.mark.parametrize("operation", ["delete", "modify"])
    def test_delete_last_approved_owner_assignment__other_owner_pending(
        self, client: TestClient, identity_factory, operation
    ):
        data_product: DataProduct = DataProductFactory()
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[
                Action.DATA_PRODUCT__DELETE_USER,
                Action.DATA_PRODUCT__UPDATE_USER,
            ],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        role = RoleFactory.data_product_owner()
        user_1, user_2 = identity_factory(), UserFactory()
        approved = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user_1.id,
            role_id=role.id,
        )
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user_2.id,
            role_id=role.id,
            decision=DecisionStatus.PENDING,
        )

        response = (
            client.delete(f"{ENDPOINT}/{approved.id}")
            if operation == "delete"
            else client.put(
                f"{ENDPOINT}/{approved.id}", json={"role_id": str(authz_role.id)}
            )
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert (
            response.json()["detail"]
            == "A data product must always be owned by at least one user"
        )

    def test_decide_assignment(self, client: TestClient):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.DATA_PRODUCT__APPROVE_USER_REQUEST],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)
        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role.id,
            decision=DecisionStatus.PENDING,
        )

        response = self.approve_data_product_role_assignment(client, assignment.id)
        assert response.status_code == 200

        data = response.json()
        assert data["id"] == str(assignment.id)
        assert data["decision"] == DecisionStatus.APPROVED

    def test_decide_assignment_generates_webhook_v2_event(self, client, capture_events):
        self.test_decide_assignment(client)
        assert_event_in_queue("data_product_role_assignment.event", capture_events)

    def test_decide_assignment_already_decided(self, client: TestClient):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.DATA_PRODUCT__APPROVE_USER_REQUEST],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)
        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role.id,
            decision=DecisionStatus.DENIED,
        )

        response = self.approve_data_product_role_assignment(client, assignment.id)

        assert response.status_code == 422
        assert "already decided" in response.json()["detail"]

    def test_decide_assignment_idempotency(self, client: TestClient):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.DATA_PRODUCT__APPROVE_USER_REQUEST],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)
        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role.id,
            decision=DecisionStatus.DENIED,
        )

        response = self.deny_data_product_role_assignment(client, assignment.id)

        assert response.status_code == 200

    def test_decide_assignment_no_role(self, client: TestClient):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.DATA_PRODUCT__APPROVE_USER_REQUEST],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=None,
        )

        response = self.approve_data_product_role_assignment(client, assignment.id)

        assert response.status_code == 422
        assert "does not have a role assignment" in response.json()["detail"]

    def test_modify_assigned_role(self, client: TestClient):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_USER],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)
        new_role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role.id,
            decision=DecisionStatus.APPROVED,
        )

        response = client.put(
            f"{ENDPOINT}/{assignment.id}", json={"role_id": str(new_role.id)}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["role"]["id"] == str(new_role.id)

    def test_modify_last_owner(self, client: TestClient):
        data_product: DataProduct = DataProductFactory()
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=RoleFactory.data_product_owner().id,
            decision=DecisionStatus.APPROVED,
        )

        response = client.put(
            f"{ENDPOINT}/{assignment.id}", json={"role_id": str(role.id)}
        )
        assert response.status_code == 403

    def test_delete_data_product_with_role_assignment(self, client: TestClient):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product: DataProduct = DataProductFactory()
        role: Role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__DELETE],
        )
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role.id,
        )

        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        data = response.json()
        assert len(data["role_assignments"]) == 1

        response = self.delete_data_product(client, data_product.id)
        assert response.status_code == 200

        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        data = response.json()
        assert len(data["role_assignments"]) == 0

    def test_history_event_created_on_data_product_role_assignment_requested(
        self, client: TestClient
    ):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__CREATE_USER],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        response = client.post(
            f"{ENDPOINT}",
            json={
                "data_product_id": str(data_product.id),
                "identity_id": str(user.id),
                "role_id": str(role.id),
            },
        )
        assert response.status_code == 200

        history = self.get_data_product_history(client, data_product.id).json()
        assert len(history) == 1

    def test_history_event_created_on_data_product_role_assignment_approved(
        self, client: TestClient
    ):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.DATA_PRODUCT__APPROVE_USER_REQUEST],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)
        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role.id,
            decision=DecisionStatus.PENDING,
        )

        response = self.approve_data_product_role_assignment(client, assignment.id)
        assert response.status_code == 200

        history = self.get_data_product_history(client, data_product.id).json()
        assert len(history) == 1

    def test_history_event_created_on_data_product_role_assignment_modified(
        self, client: TestClient
    ):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_USER],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)
        new_role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role.id,
            decision=DecisionStatus.APPROVED,
        )

        response = client.put(
            f"{ENDPOINT}/{assignment.id}", json={"role_id": str(new_role.id)}
        )
        assert response.status_code == 200

        history = self.get_data_product_history(client, data_product.id).json()
        assert len(history) == 1

    def test_history_event_created_on_data_product_role_assignment_removed(
        self, client: TestClient
    ):
        data_product: DataProduct = DataProductFactory()
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        authz_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.DATA_PRODUCT__DELETE_USER],
        )
        DataProductRoleAssignmentFactory(
            identity_id=me.id, role_id=authz_role.id, data_product_id=data_product.id
        )
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.DATA_PRODUCT)
        assignment: DataProductRoleAssignment = DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role.id,
        )

        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        assert len(response.json()["role_assignments"]) == 2

        response = self.delete_data_product_role_assignment(client, assignment.id)
        assert response.status_code == 200

        history = self.get_data_product_history(client, data_product.id).json()
        assert len(history) == 1

    def test_request_data_product_role_assignment_with_accept_permission(
        self, client: TestClient
    ):
        data_product: DataProduct = DataProductFactory()
        user: User = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role1: Role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[
                Action.DATA_PRODUCT__CREATE_USER,
                Action.DATA_PRODUCT__APPROVE_USER_REQUEST,
            ],
        )
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role1.id,
        )
        user_requester: User = UserFactory()
        role2: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        response = client.post(
            f"{ENDPOINT}",
            json={
                "data_product_id": str(data_product.id),
                "identity_id": str(user_requester.id),
                "role_id": str(role2.id),
            },
        )
        assert response.status_code == 200

        response = client.get("/api/v2/users/current/pending_actions")
        assert response.status_code == 200
        assert len(response.json()["pending_actions"]) == 0
        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        data = response.json()
        assert len(data["role_assignments"]) == 2
        assert data["role_assignments"][0].get("decision") != DecisionStatus.PENDING
        assert data["role_assignments"][1].get("decision") != DecisionStatus.PENDING

    def test_request_data_product_role_assignment_without_accept_permission(
        self, client: TestClient
    ):
        data_product: DataProduct = DataProductFactory()
        user: User = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role1: Role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__CREATE_USER],
        )
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=role1.id,
        )
        user_requester: User = UserFactory()
        role2: Role = RoleFactory(scope=Scope.DATA_PRODUCT)

        response = client.post(
            f"{ENDPOINT}",
            json={
                "data_product_id": str(data_product.id),
                "identity_id": str(user_requester.id),
                "role_id": str(role2.id),
            },
        )
        assert response.status_code == 200
        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        data = response.json()
        assert len(data["role_assignments"]) == 2
        assert (
            data["role_assignments"][0].get("decision") == DecisionStatus.PENDING
            or data["role_assignments"][1].get("decision") == DecisionStatus.PENDING
        )

    @staticmethod
    def delete_data_product(client: TestClient, data_product_id: str):
        return client.delete(f"/api/v2/data_products/{data_product_id}")

    @staticmethod
    def delete_data_product_role_assignment(client: TestClient, assignment_id):
        return client.delete(f"{ENDPOINT}/{assignment_id}")

    @staticmethod
    def approve_data_product_role_assignment(client: TestClient, assignment_id):
        return client.post(
            f"{ENDPOINT}/{assignment_id}/decide",
            json={"decision": DecisionStatus.APPROVED},
        )

    @staticmethod
    def deny_data_product_role_assignment(client: TestClient, assignment_id):
        return client.post(
            f"{ENDPOINT}/{assignment_id}/decide",
            json={"decision": DecisionStatus.DENIED},
        )

    @staticmethod
    def modify_data_product_role_assignment(client: TestClient, assignment_id, json):
        return client.put(f"{ENDPOINT}/{assignment_id}", json=json)

    @staticmethod
    def get_data_product_history(client: TestClient, data_product_id):
        return client.get(f"/api/v2/data_products/{data_product_id}/history")

    @pytest.mark.usefixtures("admin")
    def test_create_assignment__deactivated_user_returns_bad_request(
        self, client: TestClient
    ):
        data_product = DataProductFactory()
        user = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))
        role = RoleFactory(scope=Scope.DATA_PRODUCT)

        response = client.post(
            ENDPOINT,
            json={
                "data_product_id": str(data_product.id),
                "identity_id": str(user.id),
                "role_id": str(role.id),
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
