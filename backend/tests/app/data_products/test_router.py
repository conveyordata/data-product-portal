import json
import uuid
from copy import deepcopy
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.authorization.role_assignments.enums import AssignmentFilter, DecisionStatus
from app.authorization.roles.schema import Scope
from app.authorization.sync import AuthorizationSync
from app.configuration.domains.status import DomainStatus
from app.core.authz import Action
from app.data_products.model import DataProductEnvironment, DataProductVisibility
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.data_products.status import AbstractDataProductStatus
from app.events.enums import EventEntityType, EventType
from app.resource_names.enums import ResourceNameValidityType
from app.settings import settings
from app.users.notifications.model import Notification
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DataProductSettingFactory,
    DataProductTypeFactory,
    DomainFactory,
    DomainRoleAssignmentFactory,
    EnvironmentFactory,
    EnvPlatformConfigFactory,
    ExplorationFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    InputPortFactory,
    LifecycleFactory,
    MachineUserFactory,
    OutputPortFactory,
    PlatformFactory,
    RoleFactory,
    TagFactory,
    TechnicalAssetFactory,
    TechnicalAssetOutputPortAssociationFactory,
    UserFactory,
)
from tests.factories.data_product_setting_value import DataProductSettingValueFactory
from tests.factories.platform_service import PlatformServiceFactory
from tests.webhook_util import assert_event_in_queue, assert_event_not_in_queue

ENDPOINT = "/api/v2/data_products"


@pytest.fixture
def user_with_create_data_product_rights():
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(
        scope=Scope.GLOBAL,
        permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
    )
    GlobalRoleAssignmentFactory(
        identity_id=user.id,
        role_id=role.id,
    )
    return user


@pytest.fixture
def payload() -> dict[str, Any]:
    domain = DomainFactory()
    lifecycle = LifecycleFactory()
    data_product_type = DataProductTypeFactory()
    user = UserFactory()
    tag = TagFactory()
    environment = EnvironmentFactory(name="tst", is_global=False)
    return {
        "name": str(uuid.uuid4()),
        "description": "Updated Data Product Description",
        "namespace": str(uuid.uuid4()),
        "tag_ids": [str(tag.id)],
        "type_id": str(data_product_type.id),
        "owners": [str(user.id)],
        "lifecycle_id": str(lifecycle.id),
        "domain_id": str(domain.id),
        "environment_ids": [str(environment.id)],
    }


class TestDataProductsRouter:
    invalid_id = "00000000-0000-0000-0000-000000000000"

    def test_create_data_product__persists_global_environments(
        self,
        payload,
        client,
        user_with_create_data_product_rights,
        session,
        capture_events,
    ):
        payload.pop("environment_ids")
        environment = EnvironmentFactory(is_global=True)
        EnvironmentFactory(name="prd", is_global=False)
        response = self.create_data_product(client, payload)
        assert response.status_code == 200, response.text
        product = client.get(f"{ENDPOINT}/{response.json()['id']}").json()
        assert [item["environment_id"] for item in product["environments"]] == [
            str(environment.id)
        ]
        assert product["environments"][0]["creation_date"]
        events = [
            event
            for event in capture_events.captured_events
            if event.event_type() == "data_product.environment_added"
        ]
        assert len(events) == 1
        assert str(events[0].data_product_id) == product["id"]
        assert events[0].environment == environment.acronym
        assert (
            events[0].model_dump(mode="json")["creation_date"]
            == product["environments"][0]["creation_date"]
        )
        environment.is_global = False
        session.flush()
        assert [
            item["environment_id"]
            for item in client.get(f"{ENDPOINT}/{product['id']}").json()["environments"]
        ] == [str(environment.id)]

    def test_create_data_product__uses_selection_not_global_defaults(
        self, payload, client, user_with_create_data_product_rights
    ):
        EnvironmentFactory(is_global=True)
        domain = DomainFactory()
        payload["domain_id"] = str(domain.id)
        response = self.create_data_product(client, payload)
        assert response.status_code == 200, response.text
        product = client.get(f"{ENDPOINT}/{response.json()['id']}").json()
        assert [item["environment_id"] for item in product["environments"]] == payload[
            "environment_ids"
        ]

    @pytest.mark.parametrize(
        ("environment_ids", "expected_status"),
        [([], 422), (None, 422), ([str(uuid.uuid4())], 400)],
    )
    def test_create_data_product__rejects_invalid_environments(
        self,
        payload,
        client,
        user_with_create_data_product_rights,
        environment_ids,
        expected_status,
        capture_events,
    ):
        payload["environment_ids"] = environment_ids
        response = self.create_data_product(client, payload)
        assert response.status_code == expected_status, response.text
        assert_event_not_in_queue("data_product.environment_added", capture_events)

    def test_create_data_product__rejects_duplicate_environments(
        self, payload, client, user_with_create_data_product_rights
    ):
        payload["environment_ids"] *= 2
        response = self.create_data_product(client, payload)
        assert response.status_code == 400
        assert response.json()["detail"] == "Duplicate environment ids provided"

    def test_create_data_product__requires_configured_defaults(
        self, payload, client, user_with_create_data_product_rights
    ):
        payload.pop("environment_ids")
        response = self.create_data_product(client, payload)
        assert response.status_code == 400
        assert (
            response.json()["detail"]
            == "Select at least one environment for the Data Product"
        )

    def test_update_data_product__adds_environment_once(
        self, payload, client, admin, capture_events
    ):
        original = EnvironmentFactory(is_global=False)
        data_product = DataProductFactory(
            environments=[DataProductEnvironment(environment=original)]
        )
        before = client.get(f"{ENDPOINT}/{data_product.id}").json()["environments"]
        payload["environment_ids"].append(str(original.id))
        response = self.update_data_product(client, payload, data_product.id)
        assert response.status_code == 200, response.text
        after = client.get(f"{ENDPOINT}/{data_product.id}").json()["environments"]
        assert len(after) == 2
        assert (
            next(item for item in after if item["environment_id"] == str(original.id))
            == before[0]
        )
        assert (
            len(
                [
                    event
                    for event in capture_events.captured_events
                    if event.event_type() == "data_product.environment_added"
                ]
            )
            == 1
        )
        capture_events.captured_events.clear()
        response = self.update_data_product(client, payload, data_product.id)
        assert response.status_code == 200, response.text
        assert (
            client.get(f"{ENDPOINT}/{data_product.id}").json()["environments"] == after
        )
        assert_event_not_in_queue("data_product.environment_added", capture_events)
        payload.pop("environment_ids")
        payload["domain_id"] = str(DomainFactory().id)
        response = self.update_data_product(client, payload, data_product.id)
        assert response.status_code == 200, response.text
        assert (
            client.get(f"{ENDPOINT}/{data_product.id}").json()["environments"] == after
        )

    def test_update_data_product__rejects_removal(
        self, payload, client, admin, capture_events
    ):
        original = EnvironmentFactory()
        data_product = DataProductFactory(
            environments=[DataProductEnvironment(environment=original)]
        )
        response = self.update_data_product(client, payload, data_product.id)
        assert response.status_code == 400, response.text
        assert (
            response.json()["detail"]
            == "Environments cannot be removed from a Data Product"
        )
        assert_event_not_in_queue("data_product.environment_added", capture_events)

    def test_create_data_product(
        self, payload, client, user_with_create_data_product_rights
    ):
        created_data_product = self.create_data_product(client, payload)
        assert created_data_product.status_code == 200
        assert "id" in created_data_product.json()

    def test_create_data_product__domain_role_on_target(
        self, payload, client, everyone_role_permissions
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=payload["domain_id"],
            permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
        )

        with everyone_role_permissions(permissions=[]):
            response = self.create_data_product(client, payload)

        assert response.status_code == 200, response.text

    def test_create_data_product__domain_role_on_other_domain(
        self, payload, client, everyone_role_permissions
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=DomainFactory().id,
            permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
        )

        with everyone_role_permissions(permissions=[]):
            response = self.create_data_product(client, payload)

        assert response.status_code == 403

    def test_create_data_product__duplicate_name(
        self, payload, client, user_with_create_data_product_rights
    ):
        DataProductFactory(name=payload["name"])

        response = self.create_data_product(client, payload)

        assert response.status_code == 400
        assert response.json()["detail"] == (
            "A data product with this name already exists."
        )

    def test_create_data_product_generate_webhook_v2_event(
        self,
        payload,
        client,
        user_with_create_data_product_rights,
        capture_events,
    ):
        self.test_create_data_product(
            payload, client, user_with_create_data_product_rights
        )
        assert_event_in_queue("data_product.event", capture_events)

    def test_create_data_product_with_input_ports(
        self, payload, client, user_with_create_data_product_rights
    ):
        payload["input_ports"] = {
            "output_ports": [{"output_port_id": str(OutputPortFactory().id)}],
            "justification": "I am your king",
        }
        created_data_product = self.create_data_product(client, payload)
        assert created_data_product.status_code == 200
        assert "id" in created_data_product.json()

        input_ports_response = self.get_input_ports(
            client, created_data_product.json()["id"]
        )
        assert input_ports_response.status_code == 200, input_ports_response.text
        assert len(input_ports_response.json()["input_ports"]) == 1

    def test_create_data_product_no_owners(
        self, payload, client, user_with_create_data_product_rights
    ):
        create_payload = deepcopy(payload)
        create_payload["owners"] = []
        created_data_product = self.create_data_product(client, create_payload)
        assert created_data_product.status_code == 422

    def test_create_data_product_duplicate_name(
        self, payload, client, user_with_create_data_product_rights
    ):
        DataProductFactory(name=payload["name"])

        created_data_product = self.create_data_product(client, payload)
        assert created_data_product.status_code == 400

    def test_create_data_product_duplicate_namespace(
        self, payload, client, user_with_create_data_product_rights
    ):
        DataProductFactory(namespace=payload["namespace"])

        created_data_product = self.create_data_product(client, payload)
        assert created_data_product.status_code == 400

    def test_create_data_product_invalid_characters_namespace(
        self, session, payload, client, user_with_create_data_product_rights
    ):

        create_payload = deepcopy(payload)
        create_payload["namespace"] = "!"

        created_data_product = self.create_data_product(client, create_payload)
        assert created_data_product.status_code == 400

    def test_create_data_product_invalid_length_namespace(
        self, payload, client, user_with_create_data_product_rights
    ):

        create_payload = deepcopy(payload)
        create_payload["namespace"] = "a" * 256

        created_data_product = self.create_data_product(client, create_payload)
        assert created_data_product.status_code == 400

    def test_get_data_products(self, client):
        data_product = DataProductFactory()
        response = client.get(ENDPOINT)
        assert response.status_code == 200, response.text
        data = response.json()
        assert len(data["data_products"]) == 1
        assert data["data_products"][0]["id"] == str(data_product.id)

    def test_get_data_products_assignment_filter_only_assigned(self, client):
        data_product = DataProductFactory()
        data_product_not_assigned = DataProductFactory()
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[],
        )
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            role_id=role.id,
            identity_id=user.id,
        )
        response = client.get(
            ENDPOINT, params={"assignment_filter": AssignmentFilter.ONLY_ASSIGNED.value}
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert len(data["data_products"]) == 1
        assert data["data_products"][0]["id"] == str(data_product.id)
        assert data["data_products"][0]["id"] != str(data_product_not_assigned.id), (
            "Not assigned data product should be filtered"
        )

    def test_get_data_products_filters_out_hidden(self, client):
        data_product_discoverable = DataProductFactory()
        data_product_hidden_no_access = DataProductFactory(
            visibility=DataProductVisibility.HIDDEN
        )
        data_product_hidden_access = DataProductFactory(
            visibility=DataProductVisibility.HIDDEN
        )
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[],
        )
        DataProductRoleAssignmentFactory(
            data_product_id=data_product_hidden_access.id,
            role_id=role.id,
            identity_id=user.id,
        )
        response = client.get(
            ENDPOINT, params={"assignment_filter": AssignmentFilter.ALL.value}
        )
        assert response.status_code == 200, response.text
        data = response.json()
        returned_ids = {dp["id"] for dp in data["data_products"]}
        assert str(data_product_hidden_no_access.id) not in returned_ids
        assert str(data_product_discoverable.id) in returned_ids, (
            "Discoverable data product should be returned"
        )
        assert str(data_product_hidden_access.id) in returned_ids
        assert len(returned_ids) == 2

    def test_get_data_product(self, client):
        data_product = DataProductFactory()

        response = self.get_data_product(client, data_product.id)
        assert response.status_code == 200
        assert response.json()["id"] == str(data_product.id)

    def test_get_data_product_hidden_not_assigned(self, client):
        data_product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)

        response = self.get_data_product(client, data_product.id)
        assert response.status_code == 403

    def test_get_data_product_hidden(self, client):
        data_product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__READ_INTEGRATIONS],
        )
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id, role_id=role.id, identity_id=user.id
        )

        response = self.get_data_product(client, data_product.id)
        assert response.status_code == 200, response.text

    def test_get_conveyor_ide_url(self, client, monkeypatch):
        monkeypatch.setattr(
            settings, "ENABLED_PLUGINS", [*settings.ENABLED_PLUGINS, "ConveyorPlugin"]
        )
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        cvr = PlatformFactory(name="Conveyor")
        PlatformServiceFactory(platform=cvr)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__READ_INTEGRATIONS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )

        response = self.get_conveyor_ide_url(client, data_product.id)
        assert response.status_code == 501

    def test_get_technical_assets(self, client):
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)
        response = self.get_technical_assets(client, data_product.id)
        assert response.status_code == 200, f"Failed with response: {response.text}"
        assert len(response.json()) == 1
        assert response.json()["technical_assets"][0]["id"] == str(technical_asset.id)

    def test_update_data_product_no_member(self, payload, client):
        data_product = DataProductFactory()
        update_payload = deepcopy(payload)
        update_payload["name"] = "Updated Data Product"
        response = self.update_data_product(client, update_payload, data_product.id)

        assert response.status_code == 403

    def test_update_data_product(self, payload, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        update_payload = deepcopy(payload)
        update_payload["name"] = "Updated Data Product"
        response = self.update_data_product(client, update_payload, data_product.id)

        assert response.status_code == 200
        assert response.json()["id"] == str(data_product.id)

    def test_update_data_product__clears_fields(self, payload, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory(description="old", about="old")
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        payload["description"] = ""
        payload["about"] = None
        response = self.update_data_product(client, payload, data_product.id)
        assert response.status_code == 200, response.text

        updated = self.get_data_product(client, data_product.id).json()
        assert updated["description"] == ""
        assert updated["about"] is None

    def test_update_data_product__keeps_omitted_fields(self, payload, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory(about="old")
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        payload.pop("about", None)
        response = self.update_data_product(client, payload, data_product.id)
        assert response.status_code == 200, response.text

        updated = self.get_data_product(client, data_product.id).json()
        assert updated["about"] == "old"

    @pytest.mark.parametrize(
        ("field", "status_code"), [("name", 422), ("namespace", 400)]
    )
    def test_update_data_product__rejects_empty(
        self, payload, client, field, status_code
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        payload[field] = ""
        response = self.update_data_product(client, payload, data_product.id)
        assert response.status_code == status_code, response.text

    def test_create_data_product__deleting_domain(
        self, payload, client, user_with_create_data_product_rights
    ):
        domain = DomainFactory(status=DomainStatus.DELETING, finalizers=["x"])
        payload["domain_id"] = str(domain.id)
        response = self.create_data_product(client, payload)
        assert response.status_code == 409

    @pytest.mark.parametrize("same_domain", [True, False])
    def test_update_data_product__domain_id(self, payload, client, same_domain):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        if same_domain:
            payload["domain_id"] = str(data_product.domain_id)
        response = client.put(f"{ENDPOINT}/{data_product.id}", json=payload)
        assert response.status_code == (200 if same_domain else 400)
        response = self.get_data_product(client, data_product.id)
        assert response.json()["domain"]["id"] == str(data_product.domain_id)

    def test_update_data_product_domain(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        domain = DomainFactory()
        self._grant_update_properties(user, data_product)
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=domain.id,
            permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
        )

        response = self.update_data_product_domain(
            client, data_product.id, domain_id=domain.id
        )

        assert response.status_code == 200, response.text
        response = self.get_data_product(client, data_product.id)
        assert response.json()["domain"]["id"] == str(domain.id)
        history = self.get_data_product_history(client, data_product.id).json()
        assert history["events"][0]["name"] == EventType.DATA_PRODUCT_UPDATED

    def test_update_data_product_domain__requires_product_permission(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        domain = DomainFactory()
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=domain.id,
            permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
        )

        response = self.update_data_product_domain(
            client, data_product.id, domain_id=domain.id
        )

        assert response.status_code == 403

    def test_update_data_product_domain__requires_create_in_target(
        self, client, everyone_role_permissions
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        domain = DomainFactory()
        self._grant_update_properties(user, data_product)
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=DomainFactory().id,
            permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
        )

        with everyone_role_permissions(permissions=[]):
            response = self.update_data_product_domain(
                client, data_product.id, domain_id=domain.id
            )

        assert response.status_code == 403

    def test_update_data_product_domain__global_grant(
        self, client, everyone_role_permissions
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        domain = DomainFactory()
        self._grant_update_properties(user, data_product)
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=RoleFactory(
                scope=Scope.GLOBAL,
                permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
            ).id,
        )

        with everyone_role_permissions(permissions=[]):
            response = self.update_data_product_domain(
                client, data_product.id, domain_id=domain.id
            )

        assert response.status_code == 200, response.text

    @pytest.mark.usefixtures("admin")
    def test_update_data_product_domain__missing_data_product(self, client):
        response = self.update_data_product_domain(
            client, self.invalid_id, domain_id=DomainFactory().id
        )

        assert response.status_code == 404

    @pytest.mark.usefixtures("admin")
    def test_update_data_product_domain__missing_domain(self, client):
        data_product = DataProductFactory()

        response = self.update_data_product_domain(
            client, data_product.id, domain_id=self.invalid_id
        )

        assert response.status_code == 404

    def test_update_data_product_domain__deleting_data_product(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory(
            status=AbstractDataProductStatus.DELETING.value, finalizers=["x"]
        )
        domain = DomainFactory()
        self._grant_update_properties(user, data_product)
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=domain.id,
            permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
        )

        response = self.update_data_product_domain(
            client, data_product.id, domain_id=domain.id
        )

        assert response.status_code == 409

    def test_update_data_product_domain__same_domain_emits_no_event(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        self._grant_update_properties(user, data_product)
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=data_product.domain.id,
            permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
        )

        response = self.update_data_product_domain(
            client, data_product.id, domain_id=data_product.domain_id
        )

        assert response.status_code == 200, response.text
        history = self.get_data_product_history(client, data_product.id).json()
        assert history["events"] == []

    def test_update_data_product_domain__deleting_domain(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        domain = DomainFactory(status=DomainStatus.DELETING, finalizers=["x"])
        self._grant_update_properties(user, data_product)
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=domain.id,
            permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
        )

        response = self.update_data_product_domain(
            client, data_product.id, domain_id=domain.id
        )

        assert response.status_code == 409

    def test_update_data_product__ignores_visibility(self, payload, client, session):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        update_payload = deepcopy(payload)
        update_payload["visibility"] = DataProductVisibility.HIDDEN.value
        response = self.update_data_product(client, update_payload, data_product.id)

        assert response.status_code == 200
        session.refresh(data_product)
        assert data_product.visibility == DataProductVisibility.DISCOVERABLE

    def test_update_data_product_about_no_member(self, client):
        data_product = DataProductFactory()
        response = self.update_data_product_about(client, data_product.id)
        assert response.status_code == 403

    def test_update_data_product_about(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        response = self.update_data_product_about(client, data_product.id)
        assert response.status_code == 200

    def test_remove_data_product_no_member(self, client):
        data_product = DataProductFactory()
        response = self.delete_data_product(client, data_product.id)
        assert response.status_code == 403

    def test_remove_data_product_with_tag(self, client):
        data_product = DataProductFactory(tags=[TagFactory()])
        response = self.delete_data_product(client, data_product.id)
        assert response.status_code == 403

    def test_remove_data_product(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__DELETE],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        response = self.delete_data_product(client, data_product.id)
        assert response.status_code == 200

    def test_remove_data_product__notifies_members(self, client, session):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__DELETE],
        )
        member = UserFactory()
        group = GroupFactory()
        group_member = UserFactory()
        GroupMembershipFactory(group=group, member=group_member)
        for identity_id in (user.id, member.id, group.id):
            DataProductRoleAssignmentFactory(
                identity_id=identity_id,
                role_id=role.id,
                data_product_id=data_product.id,
            )
        DataProductRoleAssignmentFactory(
            identity_id=UserFactory().id,
            role_id=role.id,
            data_product_id=data_product.id,
            decision=DecisionStatus.PENDING,
        )

        response = self.delete_data_product(client, data_product.id)

        assert response.status_code == 200, response.text
        assert set(session.scalars(select(Notification.user_id))) == {
            member.id,
            group_member.id,
        }

    def test_remove_data_product__conflicting_query_id(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        allowed = DataProductFactory()
        target = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__DELETE],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=allowed.id,
        )
        response = client.delete(f"{ENDPOINT}/{target.id}", params={"id": allowed.id})
        assert response.status_code == 403
        assert client.get(f"{ENDPOINT}/{target.id}").status_code == 200

    def test_remove_data_product_with_finalizers_returns_202(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory(finalizers=["some-system"])
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__DELETE],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        response = self.delete_data_product(client, data_product.id)
        assert response.status_code == 202

    def test_add_finalizer_no_permission(self, client):
        data_product = DataProductFactory()
        response = client.post(
            f"{ENDPOINT}/{data_product.id}/finalizers",
            json={"finalizer": "my-system"},
        )
        assert response.status_code == 403

    def test_add_finalizer(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.GLOBAL__MANAGE_FINALIZERS],
        )
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
        )
        response = client.post(
            f"{ENDPOINT}/{data_product.id}/finalizers",
            json={"finalizer": "my-system"},
        )
        assert response.status_code == 200

    def test_add_finalizer__rejects_slash(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.GLOBAL__MANAGE_FINALIZERS],
        )
        GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
        response = client.post(
            f"{ENDPOINT}/{data_product.id}/finalizers",
            json={"finalizer": "team/provisioner"},
        )
        assert response.status_code == 422

    def test_remove_finalizer_no_permission(self, client):
        data_product = DataProductFactory(finalizers=["my-system"])
        response = client.delete(
            f"{ENDPOINT}/{data_product.id}/finalizers/my-system",
        )
        assert response.status_code == 403

    @pytest.mark.usefixtures("admin")
    def test_remove_finalizer_triggers_deletion(self, client):
        """Removing the last finalizer from a DELETING product deletes it."""
        from app.data_products.status import AbstractDataProductStatus

        data_product = DataProductFactory(
            finalizers=["last-one"],
            status=AbstractDataProductStatus.DELETING.value,
        )
        response = client.delete(
            f"{ENDPOINT}/{data_product.id}/finalizers/last-one",
        )
        assert response.status_code == 200
        assert self.get_data_product(client, data_product.id).status_code == 404

    @pytest.mark.usefixtures("admin")
    def test_remove_finalizer_not_last_does_not_delete(self, client):
        """Removing a finalizer when others remain leaves the product in DELETING."""
        from app.data_products.status import AbstractDataProductStatus

        data_product = DataProductFactory(
            finalizers=["a", "b"],
            status=AbstractDataProductStatus.DELETING.value,
        )
        response = client.delete(
            f"{ENDPOINT}/{data_product.id}/finalizers/a",
        )
        assert response.status_code == 200
        assert self.get_data_product(client, data_product.id).status_code == 200

    def test_update_status_not_owner(self, client):
        data_product = DataProductFactory()
        response = self.update_data_product_status(
            client, {"status": "active"}, data_product.id
        )
        assert response.status_code == 403

    def test_update_status(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_STATUS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        response = self.get_data_product(client, data_product.id)
        assert response.json()["status"] == "pending"
        _ = self.update_data_product_status(
            client, {"status": "active"}, data_product.id
        )
        response = self.get_data_product(client, data_product.id)
        assert response.json()["status"] == "active"

    def test_update_usage_not_owner(self, client):
        data_product = DataProductFactory()
        response = self.update_data_product_usage(
            client, {"usage": "new usage"}, data_product.id
        )
        assert response.status_code == 403

    def test_update_usage(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        response = self.get_data_product(client, data_product.id)
        assert response.status_code == 200
        assert response.json()["status"] == "pending"
        _ = self.update_data_product_usage(
            client, {"usage": "new usage"}, data_product.id
        )
        response = self.get_data_product(client, data_product.id)
        assert response.json()["usage"] == "new usage"

    @pytest.mark.usefixtures("admin")
    def test_get_data_product_by_id_with_invalid_id_admin(self, client):
        data_product = self.get_data_product(client, self.invalid_id)
        assert data_product.status_code == 404

    @pytest.mark.usefixtures("admin")
    def test_get_data_product_by_id_with_invalid_id_regular_user(self, client):
        data_product = self.get_data_product(client, self.invalid_id)
        assert data_product.status_code == 404

    def test_update_data_product_with_invalid_data_product_id(self, client, payload):
        data_product = self.update_data_product(client, payload, self.invalid_id)
        assert data_product.status_code == 403

    def test_remove_data_product_with_invalid_data_product_id(self, client):
        data_product = self.delete_data_product(client, self.invalid_id)
        assert data_product.status_code == 403

    def test_data_product_set_custom_setting_wrong_scope(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_SETTINGS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        setting = DataProductSettingFactory(scope="dataset")
        response = client.post(
            f"{ENDPOINT}/{data_product.id}/settings/{setting.id}?value=false"
        )
        assert response.status_code == 404, response.text

    def test_set_value_for_data_product_not_owner(self, client, capture_events):
        data_product = DataProductFactory()
        setting = DataProductSettingFactory()
        response = client.post(f"{ENDPOINT}/{data_product.id}/settings/{setting.id}")
        assert_event_not_in_queue("data_product_setting_value.event", capture_events)
        assert response.status_code == 403

    def test_data_product_set_custom_setting(self, client, capture_events):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_SETTINGS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        setting = DataProductSettingFactory()
        response = client.post(
            f"{ENDPOINT}/{data_product.id}/settings/{setting.id}?value=false"
        )
        assert response.status_code == 200
        response = client.get(f"{ENDPOINT}/{data_product.id}/settings")

        assert_event_in_queue("data_product_setting_value.event", capture_events)
        assert response.json()["data_product_settings"][0]["value"] == "false"

    def test_get_data_product_settings(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_SETTINGS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        dps = DataProductSettingValueFactory(data_product=data_product)
        response = self.get_data_product_settings(client, data_product.id)
        assert response.status_code == 200, response.text
        assert response.json()["data_product_settings"][0]["value"] == dps.value

    def test_get_data_product_graph_data(self, client):
        data_product = DataProductFactory()
        response = client.get(f"{ENDPOINT}/{data_product.id}/graph")
        assert response.status_code == 200, response.text
        assert response.json()["edges"] == []
        for node in response.json()["nodes"]:
            assert node == {
                "data": {
                    "icon_key": "default",
                    "id": str(data_product.id),
                    "link_to_id": None,
                    "name": data_product.name,
                    "domain": None,
                    "domain_id": None,
                    "description": None,
                },
                "id": str(data_product.id),
                "isMain": True,
                "type": "dataProductNode",
            }

    def test_get_data_product_graph_data_level3(self, client):
        data_product = DataProductFactory()
        output_port = OutputPortFactory(data_product=data_product)
        ta = TechnicalAssetFactory(owner=data_product)
        TechnicalAssetOutputPortAssociationFactory(
            technical_asset=ta, output_port=output_port
        )
        InputPortFactory(
            output_port=output_port,
        )
        response = client.get(f"{ENDPOINT}/{data_product.id}/graph")
        assert len(response.json()["edges"]) == 3
        assert len(response.json()["nodes"]) == 4

    def test_get_data_product_graph_data_consumer_private_output_port(self, client):
        input_port = InputPortFactory(
            output_port=OutputPortFactory(
                access_function=OutputPortAccessFunction.PRIVATE,
            )
        )
        response = client.get(
            f"{ENDPOINT}/{input_port.consuming_abstract_data_product_id}/graph"
        )

        assert response.status_code == 200, response.text
        assert len(response.json()["edges"]) == 0
        node_ids = [
            node["data"]["id"] for node in response.json()["nodes"] if node["id"]
        ]
        assert len(node_ids) == 1
        assert str(input_port.consuming_abstract_data_product_id) in node_ids
        assert str(input_port.output_port.id) not in node_ids

    def test_get_data_product_graph_data_hidden_consumer(self, client):
        ip = InputPortFactory(
            consuming_abstract_data_product=DataProductFactory(
                visibility=DataProductVisibility.HIDDEN
            )
        )
        ta = TechnicalAssetFactory(owner=ip.output_port.data_product)
        TechnicalAssetOutputPortAssociationFactory(
            technical_asset=ta, output_port=ip.output_port
        )
        response = client.get(f"{ENDPOINT}/{ip.output_port.data_product_id}/graph")
        assert response.status_code == 200, response.text
        node_ids = [node["data"]["id"] for node in response.json()["nodes"]]
        assert str(ip.output_port.data_product_id) in node_ids
        assert str(ip.consuming_abstract_data_product_id) not in node_ids

    def test_get_data_product_graph_data_exploration_included(self, client):
        data_product = DataProductFactory()
        output_port = OutputPortFactory(data_product=data_product)
        ta = TechnicalAssetFactory(owner=data_product)
        TechnicalAssetOutputPortAssociationFactory(
            technical_asset=ta, output_port=output_port
        )
        exp = ExplorationFactory()
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=exp,
        )
        response = client.get(f"{ENDPOINT}/{data_product.id}/graph")
        assert len(response.json()["edges"]) == 3
        assert len(response.json()["nodes"]) == 4

    def test_get_data_product_graph_data_filters_private_output_port_without_access(
        self, client
    ):
        data_product = DataProductFactory()
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE, data_product=data_product
        )
        response = client.get(f"{ENDPOINT}/{data_product.id}/graph")
        assert response.status_code == 200, response.text
        assert response.json()["edges"] == []

        assert output_port.id not in [node["id"] for node in response.json()["nodes"]]

    def test_get_signin_url_not_implemented(self, client, monkeypatch):
        monkeypatch.setattr(
            settings,
            "ENABLED_PLUGINS",
            [*settings.ENABLED_PLUGINS, "S3TechnicalAssetConfiguration"],
        )
        EnvironmentFactory(name="production")
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        platform = PlatformFactory(name="s3")
        PlatformServiceFactory(platform=platform)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__READ_INTEGRATIONS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        response = client.get(
            f"/api/v2/plugins/aws/url?id={data_product.id}&environment=production"
        )
        assert response.status_code == 501 or response.status_code == 400

    def test_get_databricks_url(self, client, monkeypatch):
        monkeypatch.setattr(
            settings,
            "ENABLED_PLUGINS",
            [*settings.ENABLED_PLUGINS, "DatabricksTechnicalAssetConfiguration"],
        )
        env = EnvironmentFactory(name="production")
        platform = PlatformFactory(name="Databricks")
        PlatformServiceFactory(platform=platform)
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__READ_INTEGRATIONS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        EnvPlatformConfigFactory(
            environment=env,
            platform=platform,
            config=json.dumps(
                {"workspace_urls": {str(data_product.domain.id): "test_1.com"}}
            ),
        )
        response = client.get(
            f"/api/v2/plugins/databricks/url?id={data_product.id}&environment=production"
        )
        assert response.status_code == 200
        assert response.json()["url"] == "test_1.com"

    def test_get_snowflake_url(self, client, monkeypatch):
        monkeypatch.setattr(
            settings,
            "ENABLED_PLUGINS",
            [*settings.ENABLED_PLUGINS, "SnowflakeTechnicalAssetConfiguration"],
        )
        env = EnvironmentFactory(name="production")
        platform = PlatformFactory(name="Snowflake")
        PlatformServiceFactory(platform=platform)
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__READ_INTEGRATIONS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        EnvPlatformConfigFactory(
            environment=env,
            platform=platform,
            config=json.dumps({"login_url": "test_1.com"}),
        )
        response = client.get(
            f"/api/v2/plugins/snowflake/url?id={data_product.id}&environment=production"
        )
        assert response.status_code == 200
        assert response.json()["url"] == "test_1.com"

    def test_validate_namespace(self, client):
        namespace = "test"
        response = self.validate_namespace(client, namespace)

        assert response.status_code == 200
        assert response.json()["validity"] == ResourceNameValidityType.VALID

    def test_validate_namespace_invalid_characters(self, client):
        namespace = "!"
        response = self.validate_namespace(client, namespace)
        assert response.status_code == 200
        assert (
            response.json()["validity"] == ResourceNameValidityType.INVALID_CHARACTERS
        )

    def test_validate_namespace_invalid_length(self, client):
        namespace = "a" * 256
        response = self.validate_namespace(client, namespace)
        assert response.status_code == 200
        assert response.json()["validity"] == ResourceNameValidityType.INVALID_LENGTH

    def test_validate_namespace_duplicate(self, client):
        namespace = "test"
        DataProductFactory(namespace=namespace)
        response = self.validate_namespace(client, namespace)
        assert response.status_code == 200
        assert response.json()["validity"] == ResourceNameValidityType.DUPLICATE

    def test_update_data_product_duplicate_namespace(self, payload, client: TestClient):
        namespace = "namespace"
        DataProductFactory(namespace=namespace)
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        update_payload = deepcopy(payload)
        update_payload["namespace"] = namespace
        response = self.update_data_product(client, update_payload, data_product.id)

        assert response.status_code == 400

    def test_get_data_product_event_history(
        self, payload, client: TestClient, user_with_create_data_product_rights
    ):
        created_data_product = self.create_data_product(client, payload)
        assert created_data_product.status_code == 200
        assert "id" in created_data_product.json()

        history_response = self.get_data_product_history(
            client, created_data_product.json().get("id")
        )
        assert history_response.status_code == 200, history_response.text
        assert len(history_response.json()["events"]) == 2

    def test_history_event_created_on_data_product_creation(
        self, payload, client: TestClient, user_with_create_data_product_rights
    ):
        created_data_product = self.create_data_product(client, payload)
        assert created_data_product.status_code == 200
        assert "id" in created_data_product.json()

        history = self.get_data_product_history(
            client, created_data_product.json().get("id")
        ).json()
        assert len(history["events"]) == 2

    def test_history_event_created_on_data_product_update(
        self, payload, client: TestClient
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        update_payload = deepcopy(payload)
        update_payload["name"] = "Updated Data Product"
        response = self.update_data_product(client, update_payload, data_product.id)

        assert response.status_code == 200

        history = self.get_data_product_history(client, data_product.id).json()
        assert len(history["events"]) == 1

    def test_history_event_created_on_data_product_about_update(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )
        response = self.update_data_product_about(client, data_product.id)
        assert response.status_code == 200

        history = self.get_data_product_history(client, data_product.id).json()
        assert len(history["events"]) == 1

    def test_history_event_created_on_data_product_status_update(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__UPDATE_STATUS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=data_product.id,
        )

        response = self.update_data_product_status(
            client, {"status": "active"}, data_product.id
        )
        assert response.status_code == 200

        history = self.get_data_product_history(client, data_product.id).json()
        assert len(history["events"]) == 1

    @pytest.mark.usefixtures("admin")
    def test_history_event_created_on_data_product_deletion(self, client):
        data_product = DataProductFactory()
        response = self.delete_data_product(client, data_product.id)
        assert response.status_code == 200, response.text

        history = self.get_data_product_history(client, data_product.id)
        assert history.status_code == 200, history.text
        assert len(history.json()["events"]) == 1

    @pytest.mark.usefixtures("admin")
    def test_retain_deleted_data_product_name_in_history(self, client: TestClient):
        data_product = DataProductFactory()

        response = self.delete_data_product(client, data_product.id)
        assert response.status_code == 200

        response = self.get_data_product_history(client, data_product.id)
        assert response.status_code == 200, response.text
        assert len(response.json()["events"]) == 1
        assert (
            response.json()["events"][0]["deleted_subject_identifier"]
            == data_product.name
        )

    def test_get_rolled_up_tags(self, client: TestClient):
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)
        dataset = OutputPortFactory(data_product=data_product)
        response = self.get_rolled_up_tags(client, dataset.data_product.id)
        assert response.status_code == 200, f"Response failed with: {response.text}"
        assert len(response.json()["rolled_up_tags"]) == 2
        assert dataset.tags[0].id.__str__() in [
            tag["id"] for tag in response.json()["rolled_up_tags"]
        ]
        assert technical_asset.tags[0].id.__str__() in [
            tag["id"] for tag in response.json()["rolled_up_tags"]
        ]

    def test_get_data_product_input_ports(self, client: TestClient):
        data_product = DataProductFactory()
        InputPortFactory(consuming_abstract_data_product=data_product)
        response = self.get_input_ports(client, data_product.id)
        assert response.status_code == 200, f"Response failed with: {response.text}"
        assert len(response.json()["input_ports"]) == 1

    def test_get_data_products__only_assigned_includes_group_assignments(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=user)
        directly_assigned = DataProductFactory()
        assigned_through_group = DataProductFactory()
        not_assigned = DataProductFactory()
        role = RoleFactory(scope=Scope.DATA_PRODUCT, permissions=[])
        DataProductRoleAssignmentFactory(
            data_product_id=directly_assigned.id, role_id=role.id, identity_id=user.id
        )
        DataProductRoleAssignmentFactory(
            data_product_id=assigned_through_group.id,
            role_id=role.id,
            identity_id=group.id,
        )

        response = client.get(
            ENDPOINT, params={"assignment_filter": AssignmentFilter.ONLY_ASSIGNED.value}
        )
        assert response.status_code == 200, response.text

        returned_ids = {
            data_product["id"] for data_product in response.json()["data_products"]
        }
        assert returned_ids == {
            str(directly_assigned.id),
            str(assigned_through_group.id),
        }
        assert str(not_assigned.id) not in returned_ids

    def test_get_data__products_includes_hidden_assigned_through_group(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=user)
        hidden_assigned_through_group = DataProductFactory(
            visibility=DataProductVisibility.HIDDEN
        )
        hidden_not_assigned = DataProductFactory(
            visibility=DataProductVisibility.HIDDEN
        )
        role = RoleFactory(scope=Scope.DATA_PRODUCT, permissions=[])
        DataProductRoleAssignmentFactory(
            data_product_id=hidden_assigned_through_group.id,
            role_id=role.id,
            identity_id=group.id,
        )

        response = client.get(
            ENDPOINT, params={"assignment_filter": AssignmentFilter.ALL.value}
        )
        assert response.status_code == 200, response.text

        returned_ids = {
            data_product["id"] for data_product in response.json()["data_products"]
        }
        assert str(hidden_assigned_through_group.id) in returned_ids
        assert str(hidden_not_assigned.id) not in returned_ids

    def test_get_data_product__returns_hidden_product_assigned_through_group(
        self, client, session
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=user)
        data_product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__READ_INTEGRATIONS],
        )
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id, role_id=role.id, identity_id=group.id
        )

        AuthorizationSync.rebuild(session)

        response = self.get_data_product(client, data_product.id)
        assert response.status_code == 200, response.text
        assert response.json()["id"] == str(data_product.id)

    def test_get_data_product__rejects_hidden_product_for_member_of_different_group(
        self, client
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        users_group = GroupFactory()
        assigned_group = GroupFactory()
        GroupMembershipFactory(group=users_group, member=user)
        data_product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        role = RoleFactory(scope=Scope.DATA_PRODUCT, permissions=[])
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            role_id=role.id,
            identity_id=assigned_group.id,
        )

        response = self.get_data_product(client, data_product.id)
        assert response.status_code == 403

    @pytest.mark.parametrize("identity_factory", [GroupFactory, MachineUserFactory])
    def test_create_data_product__rejects_non_user_owner(
        self,
        payload,
        client,
        user_with_create_data_product_rights,
        identity_factory,
    ):
        payload["owners"] = [str(identity_factory().id)]

        response = self.create_data_product(client, payload)

        assert response.status_code == 400
        assert response.json()["detail"] == "Only users can be Data Product owners"

    def test_create_data_product__user_owner(
        self,
        payload,
        client,
        user_with_create_data_product_rights,
    ):
        identity = UserFactory()
        payload["owners"] = [str(identity.id)]

        response = self.create_data_product(client, payload)
        assert response.status_code == 200, response.text
        data_product_id = response.json()["id"]
        assignments_response = client.get(
            "/api/v2/authz/role_assignments/data_product",
            params={"data_product_id": data_product_id},
        )
        assert assignments_response.status_code == 200
        assignments = assignments_response.json()["role_assignments"]
        assert len(assignments) == 1
        assert assignments[0]["identity"]["id"] == str(identity.id)
        assert assignments[0]["decision"] == DecisionStatus.APPROVED

        history_response = client.get(f"{ENDPOINT}/{data_product_id}/history")
        assert history_response.status_code == 200
        event = next(
            event
            for event in history_response.json()["events"]
            if event["name"] == EventType.DATA_PRODUCT_ROLE_ASSIGNMENT_CREATED
        )
        assert event["target_type"] == EventEntityType.IDENTITY
        assert event["identity"]["id"] == str(identity.id)
        assert event["identity"]["type"] == identity.type

    @staticmethod
    def _grant_update_properties(user, data_product):
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=RoleFactory(
                scope=Scope.DATA_PRODUCT,
                permissions=[Action.DATA_PRODUCT__UPDATE_PROPERTIES],
            ).id,
            data_product_id=data_product.id,
        )

    @staticmethod
    def create_data_product(client: TestClient, default_data_product_payload):
        return client.post(ENDPOINT, json=default_data_product_payload)

    @staticmethod
    def update_data_product(client: TestClient, payload, data_product_id):
        return client.put(
            f"{ENDPOINT}/{data_product_id}",
            json={k: v for k, v in payload.items() if k != "domain_id"},
        )

    @staticmethod
    def update_data_product_domain(client: TestClient, data_product_id, *, domain_id):
        return client.put(
            f"{ENDPOINT}/{data_product_id}/domain", json={"domain_id": str(domain_id)}
        )

    @staticmethod
    def update_data_product_about(client: TestClient, data_product_id):
        data = {"about": "Updated Data Product Description"}
        return client.put(f"{ENDPOINT}/{data_product_id}/about", json=data)

    @staticmethod
    def update_data_product_status(client: TestClient, status, data_product_id):
        return client.put(f"{ENDPOINT}/{data_product_id}/status", json=status)

    @staticmethod
    def update_data_product_usage(client: TestClient, usage, data_product_id):
        return client.put(f"{ENDPOINT}/{data_product_id}/usage", json=usage)

    @staticmethod
    def delete_data_product(client: TestClient, data_product_id):
        return client.delete(f"{ENDPOINT}/{data_product_id}")

    @staticmethod
    def setup_consumer_of_private_output_port(session):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        producer = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        output_port = OutputPortFactory(
            data_product=producer, access_function=OutputPortAccessFunction.PRIVATE
        )
        consumer = DataProductFactory()
        DataProductRoleAssignmentFactory(
            data_product_id=consumer.id,
            identity_id=user.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=consumer,
            status=InputPortStatus.APPROVED,
            request__requested_by=user,
        )
        other_consumer = DataProductFactory()
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=other_consumer,
            status=InputPortStatus.APPROVED,
        )
        AuthorizationSync.rebuild(session)
        return producer, output_port, consumer, other_consumer

    def test_get_data_product__hidden_producer_not_visible_to_consumer(
        self, client, session
    ):
        producer, _, _, _ = self.setup_consumer_of_private_output_port(session)

        assert self.get_data_product(client, producer.id).status_code == 403

    def test_get_data_products__hidden_producer_not_listed_for_consumer(
        self, client, session
    ):
        producer, _, _, _ = self.setup_consumer_of_private_output_port(session)

        response = client.get(
            ENDPOINT, params={"assignment_filter": AssignmentFilter.ALL.value}
        )
        assert str(producer.id) not in {
            data_product["id"] for data_product in response.json()["data_products"]
        }

    def test_get_output_port__consumer_can_read_consumed_private_output_port(
        self, client, session
    ):
        producer, output_port, _, _ = self.setup_consumer_of_private_output_port(
            session
        )

        response = client.get(f"{ENDPOINT}/{producer.id}/output_ports/{output_port.id}")

        assert response.status_code == 200, response.text
        assert response.json()["id"] == str(output_port.id)

    def test_get_output_port_graph_data__consumer_does_not_see_hidden_producer(
        self, client, session
    ):
        producer, output_port, _, _ = self.setup_consumer_of_private_output_port(
            session
        )

        response = client.get(
            f"{ENDPOINT}/{producer.id}/output_ports/{output_port.id}/graph"
        )

        assert response.status_code == 200, response.text
        assert str(producer.id) not in {
            node["data"]["id"] for node in response.json()["nodes"]
        }

    def test_get_output_port_graph_data__consumer_sees_technical_asset_of_hidden_producer(
        self, client, session
    ):
        producer, output_port, _, _ = self.setup_consumer_of_private_output_port(
            session
        )
        link = TechnicalAssetOutputPortAssociationFactory(output_port=output_port)

        response = client.get(
            f"{ENDPOINT}/{producer.id}/output_ports/{output_port.id}/graph",
            params={"level": 3},
        )

        assert response.status_code == 200, response.text
        node_ids = {node["data"]["id"] for node in response.json()["nodes"]}
        assert str(link.technical_asset.id) in node_ids
        assert str(producer.id) not in node_ids

    def test_get_output_ports__consumed_private_output_port_not_listed_for_consumer(
        self, client, session
    ):
        _, output_port, _, _ = self.setup_consumer_of_private_output_port(session)

        response = client.get("/api/v2/output_ports")

        assert response.status_code == 200, response.text
        assert str(output_port.id) not in {
            op["id"] for op in response.json()["output_ports"]
        }

    def test_get_input_ports__consumer_sees_own_private_input_port(
        self, client, session
    ):
        _, output_port, consumer, _ = self.setup_consumer_of_private_output_port(
            session
        )

        response = self.get_input_ports(client, consumer.id)

        assert response.status_code == 200, response.text
        assert [ip["output_port_id"] for ip in response.json()["input_ports"]] == [
            str(output_port.id)
        ]

    def test_get_input_ports__consumer_does_not_see_private_input_port_of_other_data_product(
        self, client, session
    ):
        _, _, _, other_consumer = self.setup_consumer_of_private_output_port(session)

        response = self.get_input_ports(client, other_consumer.id)

        assert response.status_code == 200, response.text
        assert response.json()["input_ports"] == []

    def test_revoke_input_port__consumer_can_revoke_private_input_port(
        self, client, session
    ):
        _, output_port, consumer, _ = self.setup_consumer_of_private_output_port(
            session
        )

        response = client.post(
            f"{ENDPOINT}/{consumer.id}/input_ports/{output_port.id}/revoke"
        )

        assert response.status_code == 200, response.text

    def test_get_user_requests__consumer_sees_own_private_input_port_request(
        self, client, session
    ):
        _, output_port, _, _ = self.setup_consumer_of_private_output_port(session)

        response = client.get(
            "/api/v2/users/current/my_requests", params={"hide_old_inactive": False}
        )

        assert response.status_code == 200, response.text
        assert str(output_port.id) in response.text

    @staticmethod
    def get_data_product(client: TestClient, data_product_id):
        return client.get(f"{ENDPOINT}/{data_product_id}")

    @staticmethod
    def get_technical_assets(client: TestClient, data_product_id):
        return client.get(f"{ENDPOINT}/{data_product_id}/technical_assets")

    @staticmethod
    def get_data_product_history(client: TestClient, data_product_id):
        return client.get(f"{ENDPOINT}/{data_product_id}/history")

    @staticmethod
    def get_conveyor_ide_url(client: TestClient, data_product_id):
        return client.get(f"api/v2/plugins/conveyor/url?id={data_product_id}")

    @staticmethod
    def validate_namespace(client: TestClient, namespace):
        return client.get(
            "api/v2/resource_names/validate",
            params={"resource_name": namespace, "model": "data_product"},
        )

    @staticmethod
    def get_input_ports(client: TestClient, data_product_id: UUID):
        return client.get(f"{ENDPOINT}/{data_product_id}/input_ports")

    @staticmethod
    def get_rolled_up_tags(client: TestClient, data_product_id: UUID):
        return client.get(f"{ENDPOINT}/{data_product_id}/rolled_up_tags")

    @staticmethod
    def get_data_product_settings(client: TestClient, data_product_id: UUID):
        return client.get(f"{ENDPOINT}/{data_product_id}/settings")
