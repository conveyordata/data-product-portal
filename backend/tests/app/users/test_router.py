from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.output_port.model import (
    DatasetRoleAssignment,
)
from app.authorization.roles.schema import Scope
from app.core.authz import REDACTION_VALUE
from app.core.authz.actions import AuthorizationAction
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.settings import settings
from app.users.model import User
from app.users.service import SYSTEM_ACCOUNT
from tests.app.data_products.output_port_technical_assets_link.test_router import (
    TECHNICAL_ASSETS_OUTPUT_PORTS_ENDPOINT,
)
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DatasetRoleAssignmentFactory,
    ExplorationFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    InputPortFactory,
    InputPortRequestFactory,
    MachineUserFactory,
    OutputPortFactory,
    RoleFactory,
    TechnicalAssetFactory,
    TechnicalAssetOutputPortAssociationFactory,
    UserFactory,
)

ENDPOINT = "/api/v2/users"


class TestUsersRouter:
    def test_get_users(self, client):
        UserFactory()

        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1

    def test_get_users__include_deactivated_returns_deactivated_users(self, client):
        active = UserFactory()
        deactivated = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))

        response = client.get(ENDPOINT, params={"include_deactivated": True})

        assert response.status_code == 200
        ids = {user["id"] for user in response.json()["users"]}
        assert {str(active.id), str(deactivated.id)} <= ids

    def test_get_users__leaves_out_deactivated_users_by_default(self, client):
        active = UserFactory()
        deactivated = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))

        response = client.get(ENDPOINT)

        assert response.status_code == 200
        ids = {user["id"] for user in response.json()["users"]}
        assert str(active.id) in ids
        assert str(deactivated.id) not in ids

    def test_remove_user_not_admin(self, client):
        user = UserFactory()

        response = client.delete(f"{ENDPOINT}/{user.id}")
        assert response.status_code == 403

        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        assert len(response.json()["users"]) == 2

    @pytest.mark.usefixtures("admin")
    def test_remove_user__deactivates_user(self, client, session):
        user = UserFactory()

        response = client.delete(f"{ENDPOINT}/{user.id}")

        assert response.status_code == 200, response.text
        session.expire_all()
        assert session.get(User, user.id).deactivated_at is not None
        listed = {
            u["id"]: u
            for u in client.get(ENDPOINT, params={"include_deactivated": True}).json()[
                "users"
            ]
        }
        assert listed[str(user.id)]["deactivated_at"] is not None

    @pytest.mark.usefixtures("admin")
    def test_remove_user__keeps_requests_decisions_and_ownership(self, client, session):
        user = UserFactory()
        InputPortRequestFactory(requested_by=user)
        InputPortRequestFactory(decided_by=user)
        TechnicalAssetOutputPortAssociationFactory(requested_by=user)
        ExplorationFactory(owner=user)

        response = client.delete(f"{ENDPOINT}/{user.id}")

        assert response.status_code == 200, response.text
        session.expire_all()
        assert session.get(User, user.id) is not None

    @pytest.mark.usefixtures("admin")
    def test_remove_user__keeps_role_assignments(self, client, session):
        user = UserFactory()
        data_product_assignment = DataProductRoleAssignmentFactory(
            identity_id=user.id,
            data_product_id=DataProductFactory().id,
            role_id=RoleFactory(scope=Scope.DATA_PRODUCT, permissions=[]).id,
        )
        dataset_assignment = DatasetRoleAssignmentFactory(
            user_id=user.id,
            output_port=OutputPortFactory(),
            role_id=RoleFactory(scope=Scope.DATASET, permissions=[]).id,
        )

        response = client.delete(f"{ENDPOINT}/{user.id}")

        assert response.status_code == 200, response.text
        session.expire_all()
        assert session.get(DataProductRoleAssignment, data_product_assignment.id)
        assert session.get(DatasetRoleAssignment, dataset_assignment.id)

    def test_remove_user__self_returns_bad_request(self, client, admin, session):
        response = client.delete(f"{ENDPOINT}/{admin.id}")

        assert response.status_code == 400
        session.expire_all()
        assert session.get(User, admin.id).deactivated_at is None

    @pytest.mark.usefixtures("admin")
    def test_remove_user__system_account_returns_bad_request(self, client, session):
        system_account = UserFactory(email=SYSTEM_ACCOUNT)

        response = client.delete(f"{ENDPOINT}/{system_account.id}")

        assert response.status_code == 400
        session.expire_all()
        assert session.get(User, system_account.id).deactivated_at is None

    def test_remove_users_batch__self_returns_bad_request(self, client, admin, session):
        other = UserFactory()

        response = client.request(
            "DELETE",
            f"{ENDPOINT}/batch",
            json={"ids": [str(other.id), str(admin.id)]},
        )

        assert response.status_code == 400
        session.expire_all()
        assert session.get(User, admin.id).deactivated_at is None
        assert session.get(User, other.id).deactivated_at is None

    def test_remove_user__last_user_who_can_become_admin_returns_bad_request(
        self, client, session
    ):
        actor = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__DELETE_USER]
        )
        GlobalRoleAssignmentFactory(identity_id=actor.id, role_id=role.id)
        last_eligible = UserFactory(can_become_admin=True)
        UserFactory(can_become_admin=True, deactivated_at=datetime.now(tz=timezone.utc))

        response = client.delete(f"{ENDPOINT}/{last_eligible.id}")

        assert response.status_code == 400
        session.expire_all()
        assert session.get(User, last_eligible.id).deactivated_at is None

    def test_remove_user__unknown_user_returns_not_found(self, client, admin):
        response = client.delete(f"{ENDPOINT}/{uuid4()}")

        assert response.status_code == 404

    @pytest.mark.usefixtures("admin")
    def test_reactivate_user__clears_deactivated_state(self, client, session):
        user = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))

        response = client.post(f"{ENDPOINT}/{user.id}/reactivate")

        assert response.status_code == 200, response.text
        session.expire_all()
        assert session.get(User, user.id).deactivated_at is None

    def test_reactivate_user__without_permission_returns_forbidden(
        self, client, session
    ):
        user = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))

        response = client.post(f"{ENDPOINT}/{user.id}/reactivate")

        assert response.status_code == 403
        session.expire_all()
        assert session.get(User, user.id).deactivated_at is not None

    @pytest.mark.usefixtures("admin")
    def test_reactivate_user__unknown_user_returns_not_found(self, client):
        response = client.post(f"{ENDPOINT}/{uuid4()}/reactivate")

        assert response.status_code == 404

    @pytest.mark.usefixtures("admin")
    def test_set_can_become_admin__deactivated_user_returns_bad_request(
        self, client, session
    ):
        user = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))

        response = client.put(
            f"{ENDPOINT}/set_can_become_admin",
            json={"user_id": str(user.id), "can_become_admin": True},
        )

        assert response.status_code == 400
        session.expire_all()
        assert session.get(User, user.id).can_become_admin is False

    @pytest.mark.usefixtures("admin")
    def test_set_can_become_admin__resending_for_deactivated_user_is_allowed(
        self, client
    ):
        user = UserFactory(
            can_become_admin=True, deactivated_at=datetime.now(tz=timezone.utc)
        )

        response = client.put(
            f"{ENDPOINT}/set_can_become_admin",
            json={"user_id": str(user.id), "can_become_admin": True},
        )

        assert response.status_code == 200

    def test_set_can_become_admin__deactivated_users_do_not_count(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME, can_become_admin=True)
        role = RoleFactory(
            scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__CREATE_USER]
        )
        GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
        UserFactory(can_become_admin=True, deactivated_at=datetime.now(tz=timezone.utc))

        response = client.put(
            f"{ENDPOINT}/set_can_become_admin",
            json={"user_id": str(user.id), "can_become_admin": False},
        )

        assert response.status_code == 400

    def test_post_user_not_admin(self, client):
        response = client.post(f"{ENDPOINT}")
        assert response.status_code == 403

        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        assert len(response.json()["users"]) == 1

    @pytest.mark.usefixtures("admin")
    def test_post_user(self, client):
        response = client.post(
            f"{ENDPOINT}",
            json={
                "email": "test@user.com",
                "external_id": "test-user",
                "first_name": "test",
                "last_name": "user",
            },
        )
        assert response.status_code == 200

        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        assert len(response.json()["users"]) == 2

    def test_post_has_seen_tour(self, client):
        UserFactory(external_id=settings.DEFAULT_USERNAME)
        response = client.get(f"{ENDPOINT}")
        assert len(response.json()["users"]) == 1
        assert response.json()["users"][0]["has_seen_tour"] is False
        response = client.post(f"{ENDPOINT}/current/seen_tour")
        response = client.get(f"{ENDPOINT}")
        assert len(response.json()["users"]) == 1
        assert response.json()["users"][0]["has_seen_tour"] is True
        assert response.status_code == 200

    def test_post_has_seen_tour_v2(self, client):
        UserFactory(external_id=settings.DEFAULT_USERNAME)
        response = client.get(f"{ENDPOINT}")
        assert len(response.json()["users"]) == 1
        assert response.json()["users"][0]["has_seen_tour"] is False
        response = client.post("/api/v2/users/current/seen_tour")
        response = client.get(f"{ENDPOINT}")
        assert len(response.json()["users"]) == 1
        assert response.json()["users"][0]["has_seen_tour"] is True
        assert response.status_code == 200

    @pytest.mark.usefixtures("admin")
    def test_post_user_default_admin(self, client):
        response = client.post(
            f"{ENDPOINT}",
            json={
                "email": "test@user.com",
                "external_id": "test-user",
                "first_name": "test",
                "last_name": "user",
            },
        )
        assert response.status_code == 200

        response = client.get(f"{ENDPOINT}")
        assert response.status_code == 200
        assert len(response.json()["users"]) == 2

    def test_can_become_admin_not_admin(self, client):
        user = UserFactory(
            external_id=settings.DEFAULT_USERNAME, can_become_admin=False
        )
        response = client.put(
            f"{ENDPOINT}/set_can_become_admin",
            json={
                "user_id": str(user.id),
                "can_become_admin": True,
            },
        )
        assert response.status_code == 403

    def test_can_unbecome_admin(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME, can_become_admin=True)
        UserFactory(can_become_admin=True)
        role = RoleFactory(
            scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__CREATE_USER]
        )
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
        )
        response = client.put(
            f"{ENDPOINT}/set_can_become_admin",
            json={
                "user_id": str(user.id),
                "can_become_admin": False,
            },
        )
        assert response.status_code == 200
        response = client.get(f"{ENDPOINT}")
        data = response.json()["users"]
        for user_data in data:
            if user_data["id"] == str(user.id):
                assert user_data["can_become_admin"] is False

    def test_can_not_unbecome_admin_latest_admin(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME, can_become_admin=True)
        role = RoleFactory(
            scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__CREATE_USER]
        )
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
        )
        response = client.put(
            f"{ENDPOINT}/set_can_become_admin",
            json={
                "user_id": str(user.id),
                "can_become_admin": False,
            },
        )
        assert response.status_code == 400
        response = client.get(f"{ENDPOINT}")
        data = response.json()["users"]
        for user_data in data:
            if user_data["id"] == str(user.id):
                assert user_data["can_become_admin"] is True

    def test_can_become_admin(self, client):
        user = UserFactory(
            external_id=settings.DEFAULT_USERNAME, can_become_admin=False
        )
        role = RoleFactory(
            scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__CREATE_USER]
        )
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
        )
        response = client.put(
            f"{ENDPOINT}/set_can_become_admin",
            json={
                "user_id": str(user.id),
                "can_become_admin": True,
            },
        )
        assert response.status_code == 200

        response = client.get(f"{ENDPOINT}")
        data = response.json()["users"]
        for user_data in data:
            if user_data["id"] == str(user.id):
                assert user_data["can_become_admin"] is True

    def test_get_pending_actions_no_action(self, client):
        ds = OutputPortFactory()
        TechnicalAssetOutputPortAssociationFactory(output_port=ds)
        response = client.get("/api/v2/users/current/pending_actions")
        assert response.json() == {"pending_actions": []}

    def test_get_pending_actions_input_port(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        input_port = InputPortFactory(status=DecisionStatus.PENDING)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[
                AuthorizationAction.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST
            ],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=input_port.output_port.id
        )

        response = client.get("/api/v2/users/current/pending_actions")
        assert response.status_code == 200, response.text
        assert len(response.json()["pending_actions"]) == 1
        assert not response.json()["pending_actions"][0]["input_port"][
            "consuming_abstract_data_product"
        ]["is_redacted"]
        assert (
            response.json()["pending_actions"][0]["input_port"][
                "consuming_abstract_data_product"
            ]["name"]
            != REDACTION_VALUE
        )

    def test_get_pending_actions_input_port_redacted(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        input_port = InputPortFactory(
            status=DecisionStatus.PENDING,
            consuming_abstract_data_product=DataProductFactory(
                visibility=DataProductVisibility.HIDDEN
            ),
        )
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[
                AuthorizationAction.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST
            ],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=input_port.output_port.id
        )

        response = client.get("/api/v2/users/current/pending_actions")
        assert response.status_code == 200, response.text
        assert len(response.json()["pending_actions"]) == 1
        assert response.json()["pending_actions"][0]["input_port"][
            "consuming_abstract_data_product"
        ]["is_redacted"]
        assert (
            response.json()["pending_actions"][0]["input_port"][
                "consuming_abstract_data_product"
            ]["name"]
            == REDACTION_VALUE
        )

    def test_get_pending_actions(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[
                AuthorizationAction.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK
            ],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

        ds = OutputPortFactory(data_product=data_product)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[
                AuthorizationAction.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST
            ],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        response = client.post(
            f"{TECHNICAL_ASSETS_OUTPUT_PORTS_ENDPOINT.format(data_product.id, ds.id)}/add",
            json={"technical_asset_id": f"{technical_asset.id}"},
        )
        assert response.status_code == 200
        response = client.get("/api/v2/users/current/pending_actions")
        assert response.json()["pending_actions"][0]["technical_asset_id"] == str(
            technical_asset.id
        )
        assert response.json()["pending_actions"][0]["status"] == "pending"

    def test_get_pending_actions__technical_asset_link_on_hidden_data_product(
        self, client
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        output_port = OutputPortFactory(
            data_product=DataProductFactory(visibility=DataProductVisibility.HIDDEN),
            access_function=OutputPortAccessFunction.PRIVATE,
        )
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[
                AuthorizationAction.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST
            ],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=output_port.id
        )
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=output_port, status=DecisionStatus.PENDING
        )

        response = client.get("/api/v2/users/current/pending_actions")

        assert response.status_code == 200, response.text
        assert [a["id"] for a in response.json()["pending_actions"]] == [str(link.id)]
        assert "owner" not in response.json()["pending_actions"][0]["technical_asset"]

    def test_get_current_user(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        response = client.get("/api/v2/users/current")
        assert response.status_code == 200, response.text
        assert response.json()["id"] == str(user.id)

    def test_get_current_user_my_requests(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        InputPortFactory(request__requested_by=user)
        response = client.get("/api/v2/users/current/my_requests")
        assert response.status_code == 200, response.text
        assert len(response.json()["my_requests"]) == 1

    @pytest.mark.parametrize(
        "identity_factory", [UserFactory, GroupFactory, MachineUserFactory]
    )
    def test_get_current_user_my_requests__excludes_inaccessible_role_requests(
        self, client, identity_factory
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        identity = identity_factory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[AuthorizationAction.DATA_PRODUCT__DELETE_USER],
        )
        hidden_product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        membership = DataProductRoleAssignmentFactory(
            data_product_id=hidden_product.id,
            identity_id=user.id,
            role_id=role.id,
            decision=DecisionStatus.APPROVED,
        )
        hidden_request = DataProductRoleAssignmentFactory(
            data_product_id=hidden_product.id,
            identity_id=identity.id,
            requested_by=user,
            role_id=role.id,
            decision=DecisionStatus.PENDING,
        )
        visible_request = DataProductRoleAssignmentFactory(
            data_product_id=DataProductFactory().id,
            identity_id=identity.id,
            requested_by=user,
            role_id=role.id,
            decision=DecisionStatus.PENDING,
        )
        hidden_request_id = str(hidden_request.id)
        visible_request_id = str(visible_request.id)
        membership_id = str(membership.id)

        response = client.get(f"{ENDPOINT}/current/my_requests")
        assert response.status_code == 200, response.text
        assert hidden_request_id in {
            request["id"] for request in response.json()["my_requests"]
        }

        response = client.delete(
            f"/api/v2/authz/role_assignments/data_product/{membership_id}"
        )
        assert response.status_code == 200, response.text

        response = client.get(f"{ENDPOINT}/current/my_requests")
        assert response.status_code == 200, response.text
        assert [request["id"] for request in response.json()["my_requests"]] == [
            visible_request_id
        ]

    def test_get_current_user_my_requests_redacted(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        InputPortFactory(
            request__requested_by=user,
            consuming_abstract_data_product=DataProductFactory(
                visibility=DataProductVisibility.HIDDEN
            ),
        )
        response = client.get("/api/v2/users/current/my_requests")
        assert response.status_code == 200, response.text
        assert len(response.json()["my_requests"]) == 1
        assert (
            response.json()["my_requests"][0]["input_port"][
                "consuming_abstract_data_product"
            ]["name"]
            == REDACTION_VALUE
        )

    def test_get_user_groups__returns_groups(self, client):
        user = UserFactory()
        first = GroupFactory(
            external_id="engineering",
            display_name="Engineering",
        )
        second = GroupFactory(
            external_id="finance",
            display_name="Finance",
        )
        unrelated = GroupFactory()

        GroupMembershipFactory(group=second, member=user)
        GroupMembershipFactory(group=first, member=user)

        response = client.get(f"{ENDPOINT}/{user.id}/groups")

        assert response.status_code == 200
        assert response.json() == {
            "groups": [
                {
                    "id": str(first.id),
                    "external_id": first.external_id,
                    "display_name": first.display_name,
                },
                {
                    "id": str(second.id),
                    "external_id": second.external_id,
                    "display_name": second.display_name,
                },
            ]
        }
        assert str(unrelated.id) not in response.text

    def test_get_user_groups__user_without_groups_returns_empty_list(self, client):
        user = UserFactory()

        response = client.get(f"{ENDPOINT}/{user.id}/groups")

        assert response.status_code == 200
        assert response.json() == {"groups": []}

    def test_get_user_groups__unknown_user_returns_not_found(self, client):
        response = client.get(f"{ENDPOINT}/{uuid4()}/groups")

        assert response.status_code == 404

    def test_get_current_user_groups__returns_authenticated_users_groups(self, client):
        authenticated_user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        other_user = UserFactory()

        expected_group = GroupFactory(
            external_id="engineering",
            display_name="Engineering",
        )
        other_group = GroupFactory()

        GroupMembershipFactory(group=expected_group, member=authenticated_user)
        GroupMembershipFactory(group=other_group, member=other_user)

        response = client.get(f"{ENDPOINT}/current/groups")

        assert response.status_code == 200
        assert response.json() == {
            "groups": [
                {
                    "id": str(expected_group.id),
                    "external_id": expected_group.external_id,
                    "display_name": expected_group.display_name,
                }
            ]
        }

    @pytest.mark.usefixtures("admin")
    def test_create_users_batch__creates_valid_items_and_returns_errors(
        self, client, session
    ):
        invalid_item = {
            "email": "not-an-email",
            "external_id": "invalid-user",
            "first_name": "Invalid",
            "last_name": "User",
        }

        response = client.post(
            f"{ENDPOINT}/batch",
            json={
                "items": [
                    {
                        "email": "valid@example.com",
                        "external_id": "valid-user",
                        "first_name": "Valid",
                        "last_name": "User",
                    },
                    invalid_item,
                ]
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert len(body["ids"]) == 1
        assert len(body["errors"]) == 1
        assert body["errors"][0]["item"] == invalid_item
        assert body["errors"][0]["errors"]

        created_user = session.get(User, body["ids"][0])
        assert created_user is not None
        assert created_user.external_id == "valid-user"

    def test_create_users_batch__without_permission_returns_forbidden(self, client):
        response = client.post(
            f"{ENDPOINT}/batch",
            json={
                "items": [
                    {
                        "email": "user@example.com",
                        "external_id": "user",
                        "first_name": "Test",
                        "last_name": "User",
                    }
                ]
            },
        )

        assert response.status_code == 403

    @pytest.mark.usefixtures("admin")
    @pytest.mark.parametrize(
        "items",
        [
            [],
            [{}] * (settings.MAX_ITEMS_PER_BATCH_REQUEST + 1),
        ],
    )
    def test_create_users_batch__rejects_invalid_list_size(self, client, items):
        response = client.post(
            f"{ENDPOINT}/batch",
            json={"items": items},
        )

        assert response.status_code == 422

    @pytest.mark.usefixtures("admin")
    def test_remove_users_batch__deactivates_users(self, client, session):
        first = UserFactory()
        second = UserFactory()

        response = client.request(
            "DELETE",
            f"{ENDPOINT}/batch",
            json={"ids": [str(first.id), str(second.id)]},
        )

        assert response.status_code == 204
        assert response.content == b""
        session.expire_all()
        assert session.get(User, first.id).deactivated_at is not None
        assert session.get(User, second.id).deactivated_at is not None

    @pytest.mark.usefixtures("admin")
    def test_remove_users_batch__ignores_unknown_and_wrong_identity_type_ids(
        self, client, session
    ):
        user = UserFactory()
        group = GroupFactory()

        response = client.request(
            "DELETE",
            f"{ENDPOINT}/batch",
            json={"ids": [str(user.id), str(group.id), str(uuid4())]},
        )

        assert response.status_code == 204
        session.expire_all()
        assert session.get(User, user.id).deactivated_at is not None
        assert group in session

    def test_remove_users_batch__without_permission_returns_forbidden(
        self, client, session
    ):
        user = UserFactory()

        response = client.request(
            "DELETE",
            f"{ENDPOINT}/batch",
            json={"ids": [str(user.id)]},
        )

        assert response.status_code == 403
        session.expire_all()
        assert session.get(User, user.id).deactivated_at is None

    @pytest.mark.usefixtures("admin")
    @pytest.mark.parametrize(
        "ids",
        [
            [],
            ["not-a-uuid"],
            ["00000000-0000-0000-0000-000000000001"] * 2,
            [str(uuid4()) for _ in range(settings.MAX_ITEMS_PER_BATCH_REQUEST + 1)],
        ],
    )
    def test_remove_users_batch__rejects_invalid_request(self, client, ids):
        response = client.request(
            "DELETE",
            f"{ENDPOINT}/batch",
            json={"ids": ids},
        )

        assert response.status_code == 422
