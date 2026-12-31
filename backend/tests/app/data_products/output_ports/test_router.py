import asyncio
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.abstract_data_product.input_ports.background_tasks import expire_input_ports
from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.abstract_data_product.type import AbstractDataProductType
from app.authorization.casbin.rules import ResourceRole
from app.authorization.casbin.sources import OUTPUT_PORT_READER_ROLE
from app.authorization.role_assignments.enums import AssignmentFilter, DecisionStatus
from app.authorization.roles.schema import Scope
from app.authorization.sync import AuthorizationSync
from app.configuration.access_durations.enums import AccessDurationType
from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.core.authz import REDACTION_VALUE
from app.core.authz.actions import AuthorizationAction
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.data_quality.enums import DataQualityStatus
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.data_products.output_ports.model import OutputPort
from app.events.enums import EventEntityType
from app.events.service import EventService
from app.resource_names.enums import ResourceNameValidityType
from app.settings import settings
from app.users.notifications.model import Notification
from tests.factories import (
    AccessDurationFactory,
    AccessModeFactory,
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DataProductSettingFactory,
    DataQualitySummaryFactory,
    DatasetRoleAssignmentFactory,
    ExplorationFactory,
    GlobalRoleAssignmentFactory,
    InputPortFactory,
    LifecycleFactory,
    OutputPortAccessTypeFactory,
    OutputPortFactory,
    RoleFactory,
    SizingTechnicalAssetConfigurationFactory,
    TechnicalAssetFactory,
    TechnicalAssetOutputPortAssociationFactory,
    TechnicalAssetTypeAllowedConsumersFactory,
    UserFactory,
)
from tests.session_util import holds, recorded_selects
from tests.webhook_util import assert_event_in_queue

ENDPOINT = "/api/v2/data_products/{}/output_ports"


def access_type_id(access_function: OutputPortAccessFunction) -> str:
    return str(OutputPortAccessTypeFactory(access_function=access_function).id)


def data_product_with_user_allowed_to_add_output_port(**kwargs):
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    data_product = DataProductFactory(**kwargs)
    role = RoleFactory(
        scope=Scope.DATA_PRODUCT,
        permissions=[AuthorizationAction.DATA_PRODUCT__CREATE_OUTPUT_PORT],
    )
    DataProductRoleAssignmentFactory(
        data_product_id=data_product.id, identity_id=user.id, role_id=role.id
    )
    return data_product


@pytest.fixture
def seed_time_bound_access_durations() -> None:
    for adp_type in (
        AbstractDataProductType.DATA_PRODUCT,
        AbstractDataProductType.EXPLORATION,
    ):
        AccessDurationFactory(
            abstract_data_product_type=adp_type,
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=30,
            is_default=False,
        )


@pytest.fixture
def output_port_payload(seed_time_bound_access_durations):
    user = UserFactory()
    return {
        "name": "Test Output Port",
        "description": "Test Description",
        "namespace": f"test-output-port-{uuid4()}",
        "tag_ids": [],
        "owners": [
            str(user.id),
        ],
        "access_type_id": access_type_id(OutputPortAccessFunction.RESTRICTED),
        "exploration_access_duration_type": AccessDurationType.TIME_BOUND.value,
        "data_product_access_duration_type": AccessDurationType.TIME_BOUND.value,
    }


@pytest.fixture
def output_port_event_payload():
    user = UserFactory()
    return {
        "name": "Test Output Port",
        "description": "Test Description",
        "namespace": "test-op-event-ns",
        "tag_ids": [],
        "owners": [str(user.id)],
        "access_type_id": access_type_id(OutputPortAccessFunction.RESTRICTED),
    }


# Hidden data products only accept invite-only (private) access types.
HIDDEN_DATA_PRODUCT_ACCESS_STATUSES = [
    (OutputPortAccessFunction.UNRESTRICTED, 400),
    (OutputPortAccessFunction.RESTRICTED, 400),
    (OutputPortAccessFunction.PRIVATE, 200),
]


class TestOutputPortRouter:
    invalid_id = "00000000-0000-0000-0000-000000000000"

    def test_create_dataset(self, output_port_payload, client):
        data_product = data_product_with_user_allowed_to_add_output_port()
        created_dataset = self.create_output_port(
            client, data_product.id, output_port_payload
        )
        assert created_dataset.status_code == 200, created_dataset.text
        assert "id" in created_dataset.json()

    def test_create_output_port__with_access_type(
        self, output_port_payload, client, session
    ):
        data_product = data_product_with_user_allowed_to_add_output_port()
        access_type = OutputPortAccessTypeFactory(
            name="Top Secret",
            access_function=OutputPortAccessFunction.PRIVATE,
        )
        output_port_payload["access_type_id"] = str(access_type.id)

        response = self.create_output_port(client, data_product.id, output_port_payload)

        assert response.status_code == 200, response.text
        output_port = session.get(OutputPort, response.json()["id"])
        assert output_port.access_function == OutputPortAccessFunction.PRIVATE
        assert output_port.access_type_id == access_type.id

    def test_create_output_port__unconfigured_access_duration_type(
        self, output_port_payload, client
    ):
        data_product = data_product_with_user_allowed_to_add_output_port()
        output_port_payload["exploration_access_duration_type"] = (
            AccessDurationType.PERMANENT.value
        )
        created_output_port = self.create_output_port(
            client, data_product.id, output_port_payload
        )
        assert created_output_port.status_code == 400
        assert "not a currently configured" in created_output_port.text

    def test_create_output_port(self, session, output_port_payload, client):
        data_product_id = data_product_with_user_allowed_to_add_output_port().id
        created_dataset = self.create_output_port(
            client, data_product_id, output_port_payload
        )
        assert created_dataset.status_code == 200
        assert "id" in created_dataset.json()

    def test_create_output_port__no_access_on_data_product(
        self, output_port_payload, client
    ):
        accessible_data_product = data_product_with_user_allowed_to_add_output_port()
        other_data_product = DataProductFactory()
        response = self.create_output_port(
            client, other_data_product.id, output_port_payload
        )
        assert other_data_product.id != accessible_data_product.id
        assert response.status_code == 403, response.text

    def test_create_output_port__global_permission_only(
        self, output_port_payload, client
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[AuthorizationAction.GLOBAL__CREATE_OUTPUT_PORT],
        )
        GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
        response = self.create_output_port(
            client, DataProductFactory().id, output_port_payload
        )
        assert response.status_code == 403, response.text

    def test_create_output_port__hidden_data_product_only_allows_private_output_port(
        self, output_port_payload, client
    ) -> None:
        data_product_id = data_product_with_user_allowed_to_add_output_port(
            visibility=DataProductVisibility.HIDDEN
        ).id

        for access_function, expected_status in HIDDEN_DATA_PRODUCT_ACCESS_STATUSES:
            output_port_payload["access_type_id"] = access_type_id(access_function)
            response = self.create_output_port(
                client, data_product_id, output_port_payload
            )
            assert response.status_code == expected_status, response.text

    def test_create_dataset_no_owners(self, session, output_port_payload, client):
        create_payload = deepcopy(output_port_payload)
        create_payload["owners"] = []
        created_dataset = self.create_output_port(
            client,
            data_product_with_user_allowed_to_add_output_port().id,
            create_payload,
        )
        assert created_dataset.status_code == 422

    def test_create_dataset_duplicate_namespace(
        self, session, output_port_payload, client
    ):
        OutputPortFactory(namespace=output_port_payload["namespace"])

        created_dataset = self.create_output_port(
            client,
            data_product_with_user_allowed_to_add_output_port().id,
            output_port_payload,
        )
        assert created_dataset.status_code == 400
        assert created_dataset.json()["detail"] == "Invalid namespace: DUPLICATE"

    def test_create_dataset_invalid_characters_namespace(
        self, session, output_port_payload, client
    ):
        create_payload = deepcopy(output_port_payload)
        create_payload["namespace"] = "!"

        created_dataset = self.create_output_port(
            client,
            data_product_with_user_allowed_to_add_output_port().id,
            create_payload,
        )
        assert created_dataset.status_code == 400

    def test_create_dataset_invalid_length_namespace(
        self, session, output_port_payload, client
    ):
        create_payload = deepcopy(output_port_payload)
        create_payload["namespace"] = "a" * 256

        created_dataset = self.create_output_port(
            client,
            data_product_with_user_allowed_to_add_output_port().id,
            create_payload,
        )
        assert created_dataset.status_code == 400

    def test_get_output_ports(self, client):
        ds = OutputPortFactory()
        response = client.get(ENDPOINT.format(ds.data_product.id))
        assert response.status_code == 200
        data = response.json()["output_ports"]
        assert len(data) == 1
        assert data[0]["id"] == str(ds.id)

    def test_get_output_ports__sorted_by_name(self, client):
        sales = OutputPortFactory(name="Sales Data")
        OutputPortFactory(name="Customer Data", data_product=sales.data_product)

        response = client.get(ENDPOINT.format(sales.data_product.id))

        assert response.status_code == 200, response.text
        assert [op["name"] for op in response.json()["output_ports"]] == [
            "Customer Data",
            "Sales Data",
        ]

    def test_get_output_ports__filters_private(self, client):
        unrestricted_output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED
        )
        private_output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE,
            data_product=unrestricted_output_port.data_product,
        )
        response = client.get(ENDPOINT.format(unrestricted_output_port.data_product.id))
        assert response.status_code == 200, f"Response failed with: {response.text}"
        assert len(response.json()["output_ports"]) == 1
        assert response.json()["output_ports"][0]["id"] == str(
            unrestricted_output_port.id
        )
        assert response.json()["output_ports"][0]["id"] != str(private_output_port.id)

    def test_update_dataset_no_role(self, client):
        ds = OutputPortFactory()
        update_payload = {
            "name": "new_name",
            "namespace": "new_namespace",
            "description": "new_description",
            "tags": [],
            "access_type_id": access_type_id(OutputPortAccessFunction.RESTRICTED),
        }

        updated_dataset = self.update_output_port(
            client, ds.data_product.id, ds.id, update_payload
        )

        assert updated_dataset.status_code == 403

    def test_update_output_port(self, client, seed_time_bound_access_durations):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        update_payload = {
            "name": "new_name",
            "namespace": "new_namespace",
            "description": "new_description",
            "tag_ids": [],
            "access_type_id": access_type_id(OutputPortAccessFunction.RESTRICTED),
            "data_product_access_duration_type": AccessDurationType.TIME_BOUND.value,
            "exploration_access_duration_type": AccessDurationType.TIME_BOUND.value,
        }

        updated_dataset = self.update_output_port(
            client, ds.data_product.id, ds.id, update_payload
        )

        assert updated_dataset.status_code == 200
        assert updated_dataset.json()["id"] == str(ds.id)

    def test_update_output_port__clears_fields(
        self, client, session, seed_time_bound_access_durations
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        ds = OutputPortFactory(
            description="old", about="old", lifecycle=LifecycleFactory()
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        update_payload = {
            "name": "new_name",
            "namespace": "new_namespace",
            "description": "",
            "tag_ids": [],
            "access_type_id": access_type_id(OutputPortAccessFunction.RESTRICTED),
            "data_product_access_duration_type": AccessDurationType.TIME_BOUND.value,
            "exploration_access_duration_type": AccessDurationType.TIME_BOUND.value,
            "about": None,
            "lifecycle_id": None,
        }

        response = self.update_output_port(
            client, ds.data_product.id, ds.id, update_payload
        )

        assert response.status_code == 200, response.text
        session.refresh(ds)
        assert ds.description == ""
        assert ds.about is None
        assert ds.lifecycle_id is None

    @pytest.mark.parametrize(
        ("field", "status_code"), [("name", 422), ("namespace", 400)]
    )
    def test_update_output_port__rejects_empty(
        self, client, seed_time_bound_access_durations, field, status_code
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        update_payload = {
            "name": "new_name",
            "namespace": "new_namespace",
            "description": "new_description",
            "tag_ids": [],
            "access_type_id": access_type_id(OutputPortAccessFunction.RESTRICTED),
            "data_product_access_duration_type": AccessDurationType.TIME_BOUND.value,
            "exploration_access_duration_type": AccessDurationType.TIME_BOUND.value,
            field: "",
        }

        response = self.update_output_port(
            client, ds.data_product.id, ds.id, update_payload
        )

        assert response.status_code == status_code, response.text

    def test_update_output_port__access_type(
        self, client, session, seed_time_bound_access_durations
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        access_type = OutputPortAccessTypeFactory(
            name="Top Secret",
            access_function=OutputPortAccessFunction.PRIVATE,
        )
        update_payload = {
            "name": "new_name",
            "namespace": "new_namespace",
            "description": "new_description",
            "tag_ids": [],
            "access_type_id": str(access_type.id),
            "data_product_access_duration_type": AccessDurationType.TIME_BOUND.value,
            "exploration_access_duration_type": AccessDurationType.TIME_BOUND.value,
        }

        response = self.update_output_port(
            client, ds.data_product.id, ds.id, update_payload
        )

        assert response.status_code == 200, response.text
        session.expire_all()
        output_port = session.get(OutputPort, ds.id)
        assert output_port.access_type_id == access_type.id
        assert output_port.access_function == OutputPortAccessFunction.PRIVATE
        assert not holds(ResourceRole("*", OUTPUT_PORT_READER_ROLE, ds.id))

    def test_update_output_port__unconfigured_access_duration_type(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        update_payload = {
            "name": "new_name",
            "namespace": "new_namespace",
            "description": "new_description",
            "tag_ids": [],
            "access_type_id": access_type_id(OutputPortAccessFunction.RESTRICTED),
            "data_product_access_duration_type": AccessDurationType.PERMANENT.value,
            "exploration_access_duration_type": AccessDurationType.TIME_BOUND.value,
        }

        updated_output_port = self.update_output_port(
            client, ds.data_product.id, ds.id, update_payload
        )

        assert updated_output_port.status_code == 400
        assert "not a currently configured" in updated_output_port.text

    def test_update_output_port__hidden_data_product_only_allows_private(
        self, client, seed_time_bound_access_durations
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        dp = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        ds = OutputPortFactory(
            data_product=dp, access_function=OutputPortAccessFunction.PRIVATE
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[AuthorizationAction.DATA_PRODUCT__CREATE_USER],
        )
        DataProductRoleAssignmentFactory(
            data_product_id=dp.id, identity_id=user.id, role_id=role.id
        )

        update_payload = {
            "name": "new_name",
            "namespace": "new_namespace",
            "description": "new_description",
            "tag_ids": [],
            "data_product_access_duration_type": AccessDurationType.TIME_BOUND.value,
            "exploration_access_duration_type": AccessDurationType.TIME_BOUND.value,
        }

        for access_function, expected_status in HIDDEN_DATA_PRODUCT_ACCESS_STATUSES:
            response = self.update_output_port(
                client,
                ds.data_product.id,
                ds.id,
                {**update_payload, "access_type_id": access_type_id(access_function)},
            )
            assert response.status_code == expected_status, response.text

    def test_update_output_port_about_no_role(self, client):
        ds = OutputPortFactory()
        response = self.update_output_port_about(client, ds.data_product.id, ds.id)
        assert response.status_code == 403

    def test_update_output_port_about(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        response = self.update_output_port_about(client, ds.data_product.id, ds.id)
        assert response.status_code == 200

    def test_remove_output_port_not_owner(self, client):
        ds = OutputPortFactory()
        response = self.delete_output_port(client, ds.data_product.id, ds.id)
        assert response.status_code == 403

    def test_remove_output_port(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET, permissions=[AuthorizationAction.OUTPUT_PORT__DELETE]
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        response = self.delete_output_port(client, ds.data_product.id, ds.id)
        assert response.status_code == 200

        response = self.get_output_port(client, ds.id, ds.data_product.id)
        assert response.status_code == 403

    def test_remove_output_port__notifies_owners(self, client, session):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET, permissions=[AuthorizationAction.OUTPUT_PORT__DELETE]
        )
        ds = OutputPortFactory()
        owner = UserFactory()
        for user_id in (user.id, owner.id):
            DatasetRoleAssignmentFactory(
                user_id=user_id, role_id=role.id, output_port_id=ds.id
            )

        response = self.delete_output_port(client, ds.data_product.id, ds.id)

        assert response.status_code == 200, response.text
        assert session.scalars(select(Notification.user_id)).all() == [owner.id]

    def test_remove_output_port_with_data_product_role(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[AuthorizationAction.OUTPUT_PORT__DELETE],
        )
        ds = OutputPortFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=ds.data_product.id,
        )

        response = self.delete_output_port(client, ds.data_product.id, ds.id)

        assert response.status_code == 200

    def test_get_output_port_with_invalid_id(self, client):
        dp = DataProductFactory()
        dataset = self.get_output_port(client, dp.id, self.invalid_id)
        assert dataset.status_code == 403

    def test_get_output_port(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET, permissions=[AuthorizationAction.OUTPUT_PORT__DELETE]
        )
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory(data_product=data_product)
        TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, technical_asset=technical_asset
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        dataset = self.get_output_port(client, ds.id, ds.data_product.id)
        assert dataset.status_code == 200

    @pytest.mark.parametrize(
        ("fake_allowed_consumers", "sizing_allowed_consumers", "expected"),
        [
            (None, None, "all"),
            ("data_products_and_explorations", None, "data_products_and_explorations"),
            ("data_products_and_explorations", "identities", "none"),
            ("all", "identities", "identities"),
        ],
    )
    def test_get_output_port__allowed_consumers_strictest_technical_asset_type(
        self, client, fake_allowed_consumers, sizing_allowed_consumers, expected
    ):
        output_port = OutputPortFactory()
        TechnicalAssetOutputPortAssociationFactory(output_port=output_port)
        TechnicalAssetOutputPortAssociationFactory(
            output_port=output_port,
            technical_asset=TechnicalAssetFactory(
                owner=output_port.data_product,
                configuration=SizingTechnicalAssetConfigurationFactory(),
            ),
        )
        if fake_allowed_consumers:
            TechnicalAssetTypeAllowedConsumersFactory(
                allowed_consumers=fake_allowed_consumers
            )
        if sizing_allowed_consumers:
            TechnicalAssetTypeAllowedConsumersFactory(
                technical_asset_type="SizingTechnicalAssetConfiguration",
                allowed_consumers=sizing_allowed_consumers,
            )

        response = self.get_output_port(
            client, output_port.id, output_port.data_product_id
        )

        assert response.status_code == 200, response.text
        assert response.json()["allowed_consumers"] == expected

    def test_get_output_port__allowed_consumers_all_without_technical_assets(
        self, client
    ):
        output_port = OutputPortFactory()

        response = self.get_output_port(
            client, output_port.id, output_port.data_product_id
        )

        assert response.status_code == 200, response.text
        assert response.json()["allowed_consumers"] == "all"

    @staticmethod
    def _invite_only_output_port_consumed_by_default_user(**input_port) -> OutputPort:
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        consumer = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            data_product_id=consumer.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE
        )
        InputPortFactory(
            consuming_abstract_data_product=consumer,
            output_port=output_port,
            **input_port,
        )
        return output_port

    def test_get_output_port__consumer_member_reads_invite_only(self, client):
        output_port = self._invite_only_output_port_consumed_by_default_user()

        response = self.get_output_port(
            client, output_port.id, output_port.data_product_id
        )

        assert response.status_code == 200, response.text

    def test_get_output_port__allowed_consumers_on_hidden_data_product_for_consumer(
        self, client
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        consumer = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            data_product_id=consumer.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        output_port = OutputPortFactory(
            data_product=DataProductFactory(visibility=DataProductVisibility.HIDDEN),
            access_function=OutputPortAccessFunction.PRIVATE,
        )
        InputPortFactory(
            consuming_abstract_data_product=consumer, output_port=output_port
        )
        TechnicalAssetOutputPortAssociationFactory(output_port=output_port)
        TechnicalAssetTypeAllowedConsumersFactory(
            allowed_consumers="data_products_and_explorations"
        )

        response = self.get_output_port(
            client, output_port.id, output_port.data_product_id
        )

        assert response.status_code == 200, response.text
        assert response.json()["allowed_consumers"] == "data_products_and_explorations"

    def test_get_output_port__pending_consumer_cannot_read_invite_only(self, client):
        output_port = self._invite_only_output_port_consumed_by_default_user(
            status=InputPortStatus.PENDING
        )

        response = self.get_output_port(
            client, output_port.id, output_port.data_product_id
        )

        assert response.status_code == 403

    def test_get_output_port__expired_consumer_loses_read_without_restart(
        self, client, session
    ):
        output_port = self._invite_only_output_port_consumed_by_default_user(
            request__valid_until=date.today() - timedelta(days=1),
            request__decided_by=None,
        )
        assert (
            self.get_output_port(
                client, output_port.id, output_port.data_product_id
            ).status_code
            == 200
        )

        with patch(
            "app.abstract_data_product.input_ports.background_tasks.emit_all_events",
            AsyncMock(),
        ):
            asyncio.run(expire_input_ports(session))

        response = self.get_output_port(
            client, output_port.id, output_port.data_product_id
        )
        assert response.status_code == 403

    def test_get_output_port__deduplicates_access_modes(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET, permissions=[AuthorizationAction.OUTPUT_PORT__DELETE]
        )
        data_product = DataProductFactory()
        shared_access_mode = AccessModeFactory(name="shared")
        ds = OutputPortFactory(data_product=data_product)
        TechnicalAssetOutputPortAssociationFactory(
            output_port=ds,
            technical_asset=TechnicalAssetFactory(
                owner=data_product, access_modes=[shared_access_mode]
            ),
        )
        TechnicalAssetOutputPortAssociationFactory(
            output_port=ds,
            technical_asset=TechnicalAssetFactory(
                owner=data_product, access_modes=[shared_access_mode]
            ),
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        dataset = self.get_output_port(client, ds.id, ds.data_product.id)
        assert dataset.status_code == 200
        assert len(dataset.json()["access_modes"]) == 1
        assert dataset.json()["access_modes"][0]["id"] == str(shared_access_mode.id)

    def test_update_dataset_with_invalid_dataset_id(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        update_payload = {
            "name": "new_name",
            "namespace": "new_namespace",
            "description": "new_description",
            "tags": [],
            "access_type_id": access_type_id(OutputPortAccessFunction.UNRESTRICTED),
        }
        dataset = self.update_output_port(
            client, ds.data_product.id, self.invalid_id, update_payload
        )
        assert dataset.status_code == 403

    def test_remove_dataset_with_invalid_dataset_id(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET, permissions=[AuthorizationAction.OUTPUT_PORT__DELETE]
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        dataset = self.delete_output_port(client, ds.data_product_id, self.invalid_id)
        assert dataset.status_code == 403

    def test_update_status_no_role(self, client):
        ds = OutputPortFactory()
        response = self.update_output_port_status(
            client, ds.data_product.id, ds.id, {"status": "active"}
        )
        assert response.status_code == 403

    def test_update_status(self, client):
        ds_owner = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_STATUS],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=ds_owner.id, role_id=role.id, output_port_id=ds.id
        )
        response = self.get_output_port(client, ds.id, ds.data_product.id)
        assert response.json()["status"] == "active"
        response = self.update_output_port_status(
            client, ds.data_product.id, ds.id, {"status": "pending"}
        )
        assert response.status_code == 200
        response = self.get_output_port(client, ds.id, ds.data_product.id)
        assert response.json()["status"] == "pending"

    def test_update_output_port_status(self, client):
        ds_owner = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_STATUS],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=ds_owner.id, role_id=role.id, output_port_id=ds.id
        )
        response = self.get_output_port(client, ds.id, ds.data_product.id)
        assert response.json()["status"] == "active"
        response = self.update_output_port_status(
            client, ds.data_product.id, ds.id, {"status": "pending"}
        )
        assert response.status_code == 200
        response = self.get_output_port(client, ds.id, ds.data_product.id)
        assert response.json()["status"] == "pending"

    def test_get_output_port_graph_data(self, client):
        dp = DataProductFactory()
        ds = OutputPortFactory(data_product=dp)
        response = client.get(f"{ENDPOINT.format(dp.id)}/{ds.id}/graph")
        assert response.status_code == 200, response.text
        assert response.json()["edges"] == [
            {
                "id": f"{str(dp.id)}-{str(ds.id)}-2",
                "source": f"{str(dp.id)}_2",
                "target": str(ds.id),
                "animated": True,
                "sourceHandle": "right_s",
                "targetHandle": "left_t",
            }
        ]
        nodes = response.json()["nodes"]
        dp_node = [node for node in nodes if node["type"] == "dataProductNode"][0]
        ds_node = [node for node in nodes if node["type"] == "outputPortNode"][0]
        assert dp_node == {
            "data": {
                "id": f"{str(dp.id)}",
                "name": dp.name,
                "description": None,
                "icon_key": "default",
                "domain": None,
                "domain_id": None,
                "link_to_id": None,
            },
            "id": f"{str(dp.id)}_2",
            "isMain": False,
            "type": "dataProductNode",
        }
        assert ds_node == {
            "data": {
                "icon_key": None,
                "id": str(ds.id),
                "link_to_id": str(dp.id),
                "name": ds.name,
                "domain": None,
                "domain_id": None,
                "description": None,
            },
            "id": str(ds.id),
            "isMain": True,
            "type": "outputPortNode",
        }

    @pytest.mark.parametrize(
        "visibility",
        [DataProductVisibility.DISCOVERABLE, DataProductVisibility.HIDDEN],
    )
    def test_get_output_port_graph_data__member_sees_technical_asset_owner(
        self, client, session, visibility
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        dp = DataProductFactory(visibility=visibility)
        DataProductRoleAssignmentFactory(
            data_product_id=dp.id,
            identity_id=user.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        output_port = OutputPortFactory(
            data_product=dp, access_function=OutputPortAccessFunction.PRIVATE
        )
        link = TechnicalAssetOutputPortAssociationFactory(output_port=output_port)
        AuthorizationSync.rebuild(session)

        response = client.get(
            f"{ENDPOINT.format(dp.id)}/{output_port.id}/graph", params={"level": 3}
        )

        assert response.status_code == 200, response.text
        edges = {(edge["source"], edge["target"]) for edge in response.json()["edges"]}
        assert (f"{dp.id}_2", str(link.technical_asset.id)) in edges

    def test_get_output_port_graph_data_hidden_consumer(self, client):
        output_port = OutputPortFactory()

        hidden_data_product = DataProductFactory(
            visibility=DataProductVisibility.HIDDEN
        )
        InputPortFactory(
            output_port=output_port, consuming_abstract_data_product=hidden_data_product
        )
        response = client.get(
            f"{ENDPOINT.format(output_port.data_product.id)}/{output_port.id}/graph"
        )
        assert response.status_code == 200, response.text
        nodes = response.json()["nodes"]
        assert len(nodes) == 2
        node_ids = [node["data"]["id"] for node in nodes if node["id"]]
        assert hidden_data_product.id not in node_ids

    def test_get_output_port_graph_data_exploration(self, client):
        ds = OutputPortFactory()
        exp = ExplorationFactory()
        InputPortFactory(
            output_port=ds,
            consuming_abstract_data_product=exp,
        )
        response = client.get(
            f"{ENDPOINT.format(ds.data_product.id)}/{ds.id}/graph", params={"level": 3}
        )
        assert response.status_code == 200, response.text

    def test_dataset_set_custom_setting_no_role(self, client):
        ds = OutputPortFactory()
        setting = DataProductSettingFactory(scope="dataset")
        response = client.post(
            f"{ENDPOINT.format(ds.data_product.id)}/{ds.id}/settings/{setting.id}"
        )
        assert response.status_code == 403

    def test_dataset_set_custom_setting(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_SETTINGS],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        setting = DataProductSettingFactory(scope="dataset")

        response = client.post(
            f"{ENDPOINT.format(ds.data_product.id)}/{ds.id}/settings/{setting.id}?value=false"
        )
        assert response.status_code == 200
        response = client.get(f"{ENDPOINT.format(ds.data_product.id)}/{ds.id}")
        assert response.json()["data_product_settings"][0]["value"] == "false"

    def test_output_port_set_custom_setting(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_SETTINGS],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        setting = DataProductSettingFactory(scope="dataset")

        response = client.post(
            f"{ENDPOINT.format(ds.data_product.id)}/{ds.id}/settings/{setting.id}?value=false"
        )
        assert response.status_code == 200
        response = client.get(f"{ENDPOINT.format(ds.data_product.id)}/{ds.id}")
        assert response.json()["data_product_settings"][0]["value"] == "false"

    def test_get_private_dataset_not_allowed(self, client):
        ds = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        response = self.get_output_port(client, ds.id, ds.data_product.id)
        assert response.status_code == 403

    def test_get_private_dataset_by_owner(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory.dataset_owner()
        ds = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        response = self.get_output_port(client, ds.id, ds.data_product.id)
        assert response.status_code == 200

    @pytest.mark.usefixtures("admin")
    def test_get_private_dataset_by_admin(self, client):
        ds = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        response = self.get_output_port(client, ds.id, ds.data_product.id)
        assert response.status_code == 200

    def test_get_private_datasets_not_allowed(self, client):
        ds = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        response = client.get(ENDPOINT.format(ds.data_product.id))
        assert response.status_code == 200, response.text
        assert len(response.json()["output_ports"]) == 0

    def test_get_private_datasets_by_owner(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory.data_product_owner()
        ds = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=ds.data_product.id,
        )
        response = client.get(ENDPOINT.format(ds.data_product.id))
        assert response.status_code == 200
        assert len(response.json()["output_ports"]) == 1

    @pytest.mark.usefixtures("admin")
    def test_get_private_datasets_by_admin(self, client):
        ds = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        response = client.get(ENDPOINT.format(ds.data_product.id))
        assert response.status_code == 200
        assert len(response.json()["output_ports"]) == 1

    def test_validate_namespace(self, client):
        namespace = "test"
        response = self.validate_namespace(client, namespace)

        assert response.status_code == 200
        assert response.json()["validity"] == ResourceNameValidityType.VALID.value

    def test_validate_namespace_invalid_characters(self, client):
        namespace = "!"
        response = self.validate_namespace(client, namespace)
        assert response.status_code == 200
        assert (
            response.json()["validity"]
            == ResourceNameValidityType.INVALID_CHARACTERS.value
        )

    def test_validate_namespace_invalid_length(self, client):
        namespace = "a" * 256
        response = self.validate_namespace(client, namespace)
        assert response.status_code == 200
        assert (
            response.json()["validity"] == ResourceNameValidityType.INVALID_LENGTH.value
        )

    def test_validate_namespace_duplicate(self, client):
        namespace = "test"
        OutputPortFactory(namespace=namespace)
        response = self.validate_namespace(client, namespace)
        assert response.status_code == 200
        assert response.json()["validity"] == ResourceNameValidityType.DUPLICATE.value

    def test_update_dataset_duplicate_namespace(self, client):
        namespace = "namespace"
        OutputPortFactory(namespace=namespace)
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        update_payload = {
            "name": "new_name",
            "namespace": namespace,
            "description": "new_description",
            "tag_ids": [],
            "access_type_id": access_type_id(OutputPortAccessFunction.UNRESTRICTED),
            "data_product_access_duration_type": AccessDurationType.TIME_BOUND.value,
            "exploration_access_duration_type": AccessDurationType.TIME_BOUND.value,
        }

        response = self.update_output_port(
            client, ds.data_product.id, ds.id, update_payload
        )

        assert response.status_code == 400

    def test_history_event_created_on_create_dataset(self, output_port_payload, client):
        data_product = data_product_with_user_allowed_to_add_output_port()
        created_dataset = self.create_output_port(
            client, data_product.id, output_port_payload
        )
        assert created_dataset.status_code == 200
        assert "id" in created_dataset.json()

        history = self.get_output_port_history(
            client,
            created_dataset.json().get("id"),
            data_product.id,
        )
        assert len(history.json()["events"]) == 2

    def test_get_output_port_history(self, output_port_payload, client):
        data_product = data_product_with_user_allowed_to_add_output_port()
        created_dataset = self.create_output_port(
            client, data_product.id, output_port_payload
        )
        assert created_dataset.status_code == 200
        assert "id" in created_dataset.json()

        history = self.get_output_port_history(
            client,
            created_dataset.json().get("id"),
            data_product.id,
        )
        assert history.status_code == 200
        assert len(history.json()["events"]) == 2

    def test_history_event_created_on_update_dataset(
        self, client, seed_time_bound_access_durations
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        update_payload = {
            "name": "new_name",
            "namespace": "new_namespace",
            "description": "new_description",
            "tag_ids": [],
            "access_type_id": access_type_id(OutputPortAccessFunction.UNRESTRICTED),
            "data_product_access_duration_type": AccessDurationType.TIME_BOUND.value,
            "exploration_access_duration_type": AccessDurationType.TIME_BOUND.value,
        }

        updated_dataset = self.update_output_port(
            client, ds.data_product.id, ds.id, update_payload
        )
        assert updated_dataset.status_code == 200

        history = self.get_output_port_history(client, ds.id, ds.data_product.id)
        assert len(history.json()["events"]) == 1

    def test_history_event_created_on_update_about_dataset(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        response = self.update_output_port_about(client, ds.data_product.id, ds.id)
        assert response.status_code == 200

        history = self.get_output_port_history(client, ds.id, ds.data_product.id)
        assert len(history.json()["events"]) == 1

    def test_history_event_created_on_update_status_dataset(self, client):
        ds_owner = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[AuthorizationAction.OUTPUT_PORT__UPDATE_STATUS],
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=ds_owner.id, role_id=role.id, output_port_id=ds.id
        )
        response = self.update_output_port_status(
            client, ds.data_product.id, ds.id, {"status": "pending"}
        )
        assert response.status_code == 200

        history = self.get_output_port_history(client, ds.id, ds.data_product.id)
        assert len(history.json()["events"]) == 1

    @pytest.mark.usefixtures("admin")
    def test_history_event_created_on_removing_dataset(self, client, session):
        ds = OutputPortFactory()
        response = self.delete_output_port(client, ds.data_product_id, ds.id)
        assert response.status_code == 200

        history = self.get_output_port_history(client, ds.id, ds.data_product.id)
        assert history.status_code == 404

        events = EventService(db=session).get_history(
            ds.data_product_id, EventEntityType.DATA_PRODUCT
        )
        assert len(events) == 1
        assert events[0].deleted_subject_identifier == ds.name

    def test_retain_deleted_dataset_name_in_history(self, client, session):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATASET, permissions=[AuthorizationAction.OUTPUT_PORT__DELETE]
        )
        ds = OutputPortFactory()
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        dataset_id = ds.id
        dataset_name = ds.name

        response = self.delete_output_port(client, ds.data_product_id, ds.id)
        assert response.status_code == 200

        events = EventService(db=session).get_history(
            dataset_id, EventEntityType.OUTPUT_PORT
        )
        assert len(events) == 1
        assert events[0].deleted_subject_identifier == dataset_name

    def test_create_generates_webhook_v2_event(
        self, capture_events, output_port_payload, client
    ):
        self.test_create_dataset(output_port_payload, client)
        assert_event_in_queue("output_port.event", capture_events)

    @staticmethod
    def create_output_port(client, data_product_id, output_port_payload):
        return client.post(ENDPOINT.format(data_product_id), json=output_port_payload)

    @staticmethod
    def update_output_port_status(client, data_product_id, dataset_id, status):
        return client.put(
            f"{ENDPOINT.format(data_product_id)}/{dataset_id}/status", json=status
        )

    @staticmethod
    def update_output_port(client, data_product_id, dataset_id, payload):
        return client.put(
            f"{ENDPOINT.format(data_product_id)}/{dataset_id}", json=payload
        )

    @staticmethod
    def update_output_port_about(client, data_product_id, output_port_id, payload=None):
        if payload is None:
            payload = {"about": "Updated Dataset Description"}
        return client.put(
            f"{ENDPOINT.format(data_product_id)}/{output_port_id}/about", json=payload
        )

    @staticmethod
    def delete_output_port(client, data_product_id, dataset_id):
        return client.delete(f"{ENDPOINT.format(data_product_id)}/{dataset_id}")

    @staticmethod
    def get_output_port(client, dataset_id, data_product_id):
        return client.get(f"{ENDPOINT.format(data_product_id)}/{dataset_id}")

    @staticmethod
    def validate_namespace(client, namespace):
        return client.get(
            "api/v2/resource_names/validate",
            params={"resource_name": namespace, "model": "output_port"},
        )

    @staticmethod
    def get_output_port_history(client, output_port_id, data_product_id):
        return client.get(
            f"{ENDPOINT.format(data_product_id)}/{output_port_id}/history"
        )

    @staticmethod
    def _op_endpoint(dp_id):
        return ENDPOINT.format(dp_id)

    @staticmethod
    def get_access_durations(client, data_product_id, output_port_id):
        return client.get(
            f"{ENDPOINT.format(data_product_id)}/{output_port_id}/access_durations"
        )

    def test_both_permanent(self, client):
        UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory(
            data_product_access_duration_type=AccessDurationType.PERMANENT,
            exploration_access_duration_type=AccessDurationType.PERMANENT,
        )

        response = self.get_access_durations(client, ds.data_product_id, ds.id)

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["data_product_access_duration"] == {
            "access_duration_type": "permanent",
            "days": -1,
        }
        assert body["exploration_access_duration"] == {
            "access_duration_type": "permanent",
            "days": -1,
        }

    def test_time_bound_returns_configured_days(self, client):
        UserFactory(external_id=settings.DEFAULT_USERNAME)
        AccessDurationFactory(
            abstract_data_product_type=AbstractDataProductType.DATA_PRODUCT,
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=30,
        )
        AccessDurationFactory(
            abstract_data_product_type=AbstractDataProductType.EXPLORATION,
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=14,
        )
        ds = OutputPortFactory(
            data_product_access_duration_type=AccessDurationType.TIME_BOUND,
            exploration_access_duration_type=AccessDurationType.TIME_BOUND,
        )

        response = self.get_access_durations(client, ds.data_product_id, ds.id)

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["data_product_access_duration"] == {
            "access_duration_type": "time_bound",
            "days": 30,
        }
        assert body["exploration_access_duration"] == {
            "access_duration_type": "time_bound",
            "days": 14,
        }

    def test_private_dataset_forbidden_for_non_member(self, client):
        UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)

        response = self.get_access_durations(client, ds.data_product_id, ds.id)

        assert response.status_code == 403

    def test_unknown_output_port_returns_403(self, client):
        UserFactory(external_id=settings.DEFAULT_USERNAME)
        dp = DataProductFactory()

        response = self.get_access_durations(client, dp.id, uuid4())

        assert response.status_code == 403

    def test_wrong_data_product_id_returns_404(self, client):
        UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()
        other_dp = DataProductFactory()

        response = self.get_access_durations(client, other_dp.id, ds.id)

        assert response.status_code == 404


class TestGetOutputPorts:
    ENDPOINT = "/api/v2/output_ports"

    def test_get_output_ports__sorted_by_name(self, client):
        OutputPortFactory(name="Sales Data")
        OutputPortFactory(name="Customer Data")

        response = client.get(self.ENDPOINT)

        assert response.status_code == 200, response.text
        assert [op["name"] for op in response.json()["output_ports"]] == [
            "Customer Data",
            "Sales Data",
        ]

    def test_get_output_ports__only_assigned(self, client):
        assigned = OutputPortFactory()
        OutputPortFactory()
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        DatasetRoleAssignmentFactory(
            output_port=assigned,
            user_id=user.id,
            role_id=RoleFactory.dataset_owner().id,
            decision=DecisionStatus.APPROVED,
        )

        response = client.get(
            self.ENDPOINT,
            params={"assignment_filter": AssignmentFilter.ONLY_ASSIGNED.value},
        )

        assert response.status_code == 200, response.text
        assert [op["id"] for op in response.json()["output_ports"]] == [
            str(assigned.id)
        ]

    def test_get_output_ports__excludes_private_output_port(self, client):
        UserFactory(external_id=settings.DEFAULT_USERNAME)
        unrestricted = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED
        )
        OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)

        response = client.get(self.ENDPOINT)

        assert response.status_code == 200, response.text
        assert [op["id"] for op in response.json()["output_ports"]] == [
            str(unrestricted.id)
        ]

    def test_get_output_ports__counts_and_data_product_name(self, client):
        output_port = OutputPortFactory()
        TechnicalAssetOutputPortAssociationFactory(output_port=output_port)
        InputPortFactory(output_port=output_port)

        response = client.get(self.ENDPOINT)

        assert response.status_code == 200, response.text
        [item] = response.json()["output_ports"]
        assert item["data_product_name"] == output_port.data_product.name
        assert item["technical_assets_count"] == 1
        assert item["abstract_data_product_count"] == 1

    def test_get_output_ports__strictest_allowed_consumers(self, client):
        unlinked = OutputPortFactory()
        identities_only = OutputPortFactory()
        TechnicalAssetOutputPortAssociationFactory(output_port=identities_only)
        nobody = OutputPortFactory()
        TechnicalAssetOutputPortAssociationFactory(output_port=nobody)
        TechnicalAssetOutputPortAssociationFactory(
            output_port=nobody,
            technical_asset=TechnicalAssetFactory(
                configuration=SizingTechnicalAssetConfigurationFactory(),
                owner=nobody.data_product,
            ),
        )
        TechnicalAssetTypeAllowedConsumersFactory(
            allowed_consumers=AllowedConsumers.IDENTITIES
        )
        TechnicalAssetTypeAllowedConsumersFactory(
            technical_asset_type="SizingTechnicalAssetConfiguration",
            allowed_consumers=AllowedConsumers.DATA_PRODUCTS_AND_EXPLORATIONS,
        )

        response = client.get(self.ENDPOINT)

        assert response.status_code == 200, response.text
        assert {
            port["id"]: port["allowed_consumers"]
            for port in response.json()["output_ports"]
        } == {
            str(unlinked.id): "all",
            str(identities_only.id): "identities",
            str(nobody.id): "none",
        }

    def test_get_output_ports__query_count_is_constant(self, client, session):
        def count_queries() -> int:
            session.expire_all()
            with recorded_selects() as queries:
                assert client.get(self.ENDPOINT).status_code == 200
            return len(queries)

        TechnicalAssetOutputPortAssociationFactory()
        count_queries()
        baseline = count_queries()
        for _ in range(4):
            TechnicalAssetOutputPortAssociationFactory()

        assert count_queries() == baseline

    def test_get_output_ports__redacts_hidden_data_product_name(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        output_port = OutputPortFactory(
            data_product=data_product,
            access_function=OutputPortAccessFunction.PRIVATE,
        )
        DatasetRoleAssignmentFactory(
            output_port=output_port,
            user_id=user.id,
            role_id=RoleFactory.dataset_owner().id,
            decision=DecisionStatus.APPROVED,
        )

        response = client.get(self.ENDPOINT)

        assert response.status_code == 200, response.text
        [item] = response.json()["output_ports"]
        assert item["data_product_name"] == REDACTION_VALUE
        assert item["domain"]["id"] == str(data_product.domain.id)

    def test_get_output_ports__member_sees_hidden_data_product_name(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        OutputPortFactory(
            data_product=data_product,
            access_function=OutputPortAccessFunction.PRIVATE,
        )

        response = client.get(self.ENDPOINT)

        assert response.status_code == 200, response.text
        [item] = response.json()["output_ports"]
        assert item["data_product_name"] == data_product.name

    @pytest.mark.parametrize("data_quality_status", [None, *DataQualityStatus])
    def test_get_output_ports__data_quality_status(self, client, data_quality_status):
        output_port = OutputPortFactory()
        if data_quality_status is not None:
            DataQualitySummaryFactory(
                output_port_id=output_port.id, overall_status=data_quality_status
            )

        response = client.get(self.ENDPOINT)

        assert response.status_code == 200, response.text
        assert (
            response.json()["output_ports"][0]["data_quality_status"]
            == data_quality_status
        )

    def test_get_output_ports__matches_latest_quality_summary(self, client):
        output_port = OutputPortFactory()
        now = datetime.now(UTC)
        for data_quality_status, created_at in [
            (DataQualityStatus.FAILURE, now - timedelta(days=1)),
            (DataQualityStatus.SUCCESS, now),
            (DataQualityStatus.WARNING, now),
            (DataQualityStatus.ERROR, now - timedelta(days=2)),
        ]:
            DataQualitySummaryFactory(
                output_port_id=output_port.id,
                overall_status=data_quality_status,
                created_at=created_at,
            )

        response = client.get(self.ENDPOINT)

        assert response.status_code == 200, response.text
        data_quality_status = response.json()["output_ports"][0]["data_quality_status"]
        assert data_quality_status in (
            DataQualityStatus.SUCCESS,
            DataQualityStatus.WARNING,
        )

        summary_response = client.get(
            f"{ENDPOINT.format(output_port.data_product_id)}/{output_port.id}/data_quality_summary"
        )
        assert summary_response.status_code == 200, summary_response.text
        assert data_quality_status == summary_response.json()["overall_status"]
