from unittest.mock import patch

import pytest

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.roles.schema import Scope
from app.core.authz import Action
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.plugins.registry import plugin_registry
from app.settings import settings
from tests.conftest import (
    webhook_v2_input_port_events_from_technical_asset_output_port_link,
)
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DatasetRoleAssignmentFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    TechnicalAssetFactory,
    TechnicalAssetOutputPortAssociationFactory,
    TechnicalAssetTypeAllowedConsumersFactory,
    UserFactory,
)
from tests.factories.access_mode import AccessModeFactory
from tests.webhook_util import assert_event_in_queue, assert_event_not_in_queue

TECHNICAL_ASSETS_OUTPUT_PORTS_ENDPOINT = (
    "api/v2/data_products/{}/output_ports/{}/technical_assets"
)


class TestOutputPortsTechnicalAssetsLinkRouter:
    invalid_id = "00000000-0000-0000-0000-000000000000"

    def test_request_technical_asset_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory(data_product=data_product)

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 200

    def test_request_technical_asset_link_generates_webhook_v2_event(
        self, client, capture_events
    ):
        self.test_request_technical_asset_link(client)
        assert_event_in_queue("output_port_technical_asset_link.event", capture_events)

    @pytest.mark.parametrize("enabled", [True, False])
    def test_request_technical_asset_link_with_consumers_and_event_sending_active_generates_webhook_v2_event(
        self, client, capture_events, enabled: bool
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory(data_product=data_product)
        InputPortFactory(output_port=ds)

        with webhook_v2_input_port_events_from_technical_asset_output_port_link(
            enabled=enabled
        ):
            response = self.request_technical_asset_output_port_link(
                client, data_product.id, technical_asset.id, ds.id
            )
        assert response.status_code == 200
        assert_event_in_queue("output_port_technical_asset_link.event", capture_events)
        if enabled:
            assert_event_in_queue("input_port.event", capture_events)
        else:
            assert_event_not_in_queue("input_port.event", capture_events)

    def test_request_technical_asset_link_incompatible_access_modes(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

        technical_asset = TechnicalAssetFactory(
            owner=data_product,
            access_modes=[AccessModeFactory(name="different")],
        )
        ds = OutputPortFactory(data_product=data_product)

        TechnicalAssetOutputPortAssociationFactory(
            technical_asset=TechnicalAssetFactory(
                access_modes=[AccessModeFactory(name="a name")]
            ),
            output_port=ds,
        )

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 409, response.text
        assert "incompatible" in response.text, response.text

    def test_link_output_port_to_technical_asset__type_without_consumers(
        self, client, fake_plugin_without_consumers
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )
        technical_asset = TechnicalAssetFactory(owner=data_product)
        output_port = OutputPortFactory(data_product=data_product)

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, output_port.id
        )
        assert response.status_code == 409, response.text
        assert "cannot be linked" in response.text, response.text

    @staticmethod
    def _linker_of_output_port_with_consumers(
        *consumer_statuses: InputPortStatus, allowed_consumers: str = "identities"
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )
        technical_asset = TechnicalAssetFactory(owner=data_product)
        output_port = OutputPortFactory(data_product=data_product)
        for index, consumer_status in enumerate(consumer_statuses):
            InputPortFactory(
                output_port=output_port,
                consuming_abstract_data_product=DataProductFactory(
                    name=f"Consumer {index}"
                ),
                status=consumer_status,
            )
        TechnicalAssetTypeAllowedConsumersFactory(allowed_consumers=allowed_consumers)
        return data_product, technical_asset, output_port

    @pytest.mark.parametrize(
        "consumer_status", [InputPortStatus.APPROVED, InputPortStatus.PENDING]
    )
    def test_link_output_port_to_technical_asset__cuts_off_consumers(
        self, client, consumer_status
    ):
        data_product, technical_asset, output_port = (
            self._linker_of_output_port_with_consumers(consumer_status)
        )

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, output_port.id
        )

        assert response.status_code == 409, response.text
        assert response.json()["detail"] == (
            "This would cut off current consumers: Consumer 0"
        )

    def test_link_output_port_to_technical_asset__cuts_off_users_and_groups(
        self, client
    ):
        data_product, technical_asset, output_port = (
            self._linker_of_output_port_with_consumers(
                allowed_consumers="data_products_and_explorations"
            )
        )
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=None,
            consuming_identity=UserFactory(first_name="Jane", last_name="Doe"),
        )

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, output_port.id
        )

        assert response.status_code == 409, response.text
        assert response.json()["detail"] == (
            "This would cut off current consumers: Jane Doe"
        )

    def test_link_output_port_to_technical_asset__names_five_consumers(self, client):
        data_product, technical_asset, output_port = (
            self._linker_of_output_port_with_consumers(*[InputPortStatus.APPROVED] * 7)
        )

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, output_port.id
        )

        assert response.status_code == 409, response.text
        assert response.json()["detail"] == (
            "This would cut off current consumers: Consumer 0, Consumer 1,"
            " Consumer 2, Consumer 3, Consumer 4 and 2 more"
        )

    def test_link_output_port_to_technical_asset__counts_hidden_consumers_without_naming(
        self, client
    ):
        data_product, technical_asset, output_port = (
            self._linker_of_output_port_with_consumers(InputPortStatus.APPROVED)
        )
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=DataProductFactory(
                name="Secret project", visibility=DataProductVisibility.HIDDEN
            ),
        )

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, output_port.id
        )

        assert response.status_code == 409, response.text
        assert response.json()["detail"] == (
            "This would cut off current consumers: Consumer 0 and 1 more"
        )

    def test_link_output_port_to_technical_asset__former_consumers_dont_count(
        self, client
    ):
        data_product, technical_asset, output_port = (
            self._linker_of_output_port_with_consumers(
                InputPortStatus.EXPIRED, InputPortStatus.DENIED
            )
        )

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, output_port.id
        )

        assert response.status_code == 200, response.text

    def test_link_output_port_to_technical_asset__plugin_not_installed(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )
        technical_asset = TechnicalAssetFactory(owner=data_product)
        output_port = OutputPortFactory(data_product=data_product)

        with patch.object(plugin_registry, "discovered", return_value=[]):
            response = self.request_technical_asset_output_port_link(
                client, data_product.id, technical_asset.id, output_port.id
            )

        assert response.status_code == 400, response.text
        assert "is not installed" in response.text, response.text

    @patch(
        "app.data_products.output_port_technical_assets_link.router.email.send_link_output_port_email"
    )
    def test_request_technical_asset_link_email_not_sent_when_requester_is_only_approver(
        self, mock_send_email, client
    ):
        requester = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        request_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        DataProductRoleAssignmentFactory(
            identity_id=requester.id,
            role_id=request_role.id,
            data_product_id=data_product.id,
        )
        output_port = OutputPortFactory(data_product=data_product)
        technical_asset = TechnicalAssetFactory(owner=data_product)
        approver_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            user_id=requester.id,
            role_id=approver_role.id,
            output_port=output_port,
        )

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, output_port.id
        )

        assert response.status_code == 200
        mock_send_email.assert_not_called()

    @patch(
        "app.data_products.output_port_technical_assets_link.router.email.send_link_output_port_email"
    )
    def test_request_technical_asset_link_email_excludes_requester_from_approvers(
        self, mock_send_email, client
    ):
        requester = UserFactory(external_id=settings.DEFAULT_USERNAME)
        other_approver = UserFactory()
        data_product = DataProductFactory()
        request_role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        DataProductRoleAssignmentFactory(
            identity_id=requester.id,
            role_id=request_role.id,
            data_product_id=data_product.id,
        )
        output_port = OutputPortFactory(data_product=data_product)
        technical_asset = TechnicalAssetFactory(owner=data_product)
        approver_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        for user in [requester, other_approver]:
            DatasetRoleAssignmentFactory(
                user_id=user.id,
                role_id=approver_role.id,
                output_port=output_port,
            )

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, output_port.id
        )

        assert response.status_code == 200
        mock_send_email.assert_called_once()
        approvers = mock_send_email.call_args.kwargs["approvers"]
        assert {approver.id for approver in approvers} == {other_approver.id}
        assert requester.id not in {approver.id for approver in approvers}

    def test_request_technical_asset_link_on_output_port_with_diff_parent(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory()

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 404

    def test_request_already_exists(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory(data_product=data_product)

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 200
        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 400

    def test_request_technical_asset_link_private_output_port_no_access(self, client):
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 403

    def test_request_technical_asset_link_private_output_port(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE, data_product=data_product
        )
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )
        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 200, (
            "Since the user is part of the data product, they should be able to request a link to a private output port"
        )

    def test_request_technical_asset_remove(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory(data_product=data_product)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[
                Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK,
                Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS,
            ],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )
        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )

        assert response.status_code == 200

        response = self.request_technical_asset_output_port_unlink(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 200

    def test_request_technical_asset_remove_new(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory(data_product=data_product)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[
                Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK,
                Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS,
            ],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )
        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )

        assert response.status_code == 200

        response = self.request_technical_asset_output_port_unlink(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 200

    @pytest.mark.usefixtures("admin")
    def test_request_technical_asset_link_by_admin(self, client):
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)

        ds = OutputPortFactory(data_product=data_product)

        link = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert link.status_code == 200

    def test_approve_technical_asset_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.PENDING
        )
        response = self.approve_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, link.output_port.id
        )
        assert response.status_code == 200, response.text

    def test_approve_output_port_technical_asset_link__type_without_consumers(
        self, client, fake_plugin_without_consumers
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        output_port = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=output_port.id
        )
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=output_port, status=DecisionStatus.PENDING
        )

        response = self.approve_link_between_technical_asset_and_output_port(
            client,
            output_port.data_product.id,
            link.technical_asset.id,
            link.output_port.id,
        )
        assert response.status_code == 409, response.text

    def test_approve_link_between_technical_asset_and_output_port(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.PENDING
        )
        response = self.approve_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, link.output_port.id
        )
        assert response.status_code == 200, response.text

    @pytest.mark.usefixtures("admin")
    def test_approve_technical_asset_link_by_admin(self, client):
        ds = OutputPortFactory()
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.PENDING
        )

        response = self.approve_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, link.output_port.id
        )
        assert response.status_code == 200

    def test_not_owner_cannot_approved_link(self, client):
        ds = OutputPortFactory()
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.PENDING
        )

        response = self.approve_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, link.output_port.id
        )
        assert response.status_code == 403
        assert (
            response.json()["detail"]
            == "You don't have permission to perform this action"
        )

    def test_deny_technical_asset_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.PENDING
        )
        response = self.deny_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, link.output_port.id
        )
        assert response.status_code == 200

    def test_deny_technical_asset_link__type_without_consumers(
        self, client, fake_plugin_without_consumers
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        output_port = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=output_port.id
        )
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=output_port, status=DecisionStatus.PENDING
        )

        response = self.deny_link_between_technical_asset_and_output_port(
            client,
            output_port.data_product.id,
            link.technical_asset.id,
            output_port.id,
        )

        assert response.status_code == 200, response.text

    def test_remove_technical_asset_link__pending_link_of_type_without_consumers(
        self, client, fake_plugin_without_consumers
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        output_port = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            data_product_id=output_port.data_product.id,
        )
        technical_asset = TechnicalAssetFactory(owner=output_port.data_product)
        TechnicalAssetOutputPortAssociationFactory(
            output_port=output_port,
            technical_asset=technical_asset,
            status=DecisionStatus.PENDING,
        )

        response = self.request_technical_asset_output_port_unlink(
            client, output_port.data_product.id, technical_asset.id, output_port.id
        )

        assert response.status_code == 200, response.text

    def test_deny_link_between_technical_asset_and_output_port(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.PENDING
        )
        response = self.deny_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, link.output_port.id
        )
        assert response.status_code == 200

    @pytest.mark.usefixtures("admin")
    def test_deny_technical_asset_link_by_admin(self, client):
        ds = OutputPortFactory()
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.PENDING
        )

        response = self.deny_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, link.output_port.id
        )
        assert response.status_code == 200

    @pytest.mark.usefixtures("admin")
    def test_deny_technical_asset_link__already_approved(self, client):
        ds = OutputPortFactory()
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.APPROVED
        )

        response = self.deny_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, link.output_port.id
        )
        assert response.status_code == 409

    def test_not_owner_cannot_deny_link(self, client):
        ds = OutputPortFactory()
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.PENDING
        )

        response = self.deny_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, link.output_port.id
        )
        assert response.status_code == 403
        assert (
            response.json()["detail"]
            == "You don't have permission to perform this action"
        )

    @pytest.mark.parametrize(
        ("decide", "expected_status"),
        [
            ("approve_link_between_technical_asset_and_output_port", "approved"),
            ("deny_link_between_technical_asset_and_output_port", "denied"),
        ],
    )
    def test_decide_technical_asset_link__output_port_role_on_hidden_data_product(
        self, client, session, decide, expected_status
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        output_port = OutputPortFactory(
            data_product=DataProductFactory(visibility=DataProductVisibility.HIDDEN),
            access_function=OutputPortAccessFunction.PRIVATE,
        )
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=output_port.id
        )
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=output_port, status=DecisionStatus.PENDING
        )

        response = getattr(self, decide)(
            client,
            output_port.data_product.id,
            link.technical_asset.id,
            output_port.id,
        )

        assert response.status_code == 200, response.text
        session.refresh(link)
        assert link.status == expected_status

    def test_remove_technical_asset_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=ds.data_product.id
        )
        technical_asset = TechnicalAssetFactory(owner=ds.data_product)
        TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, technical_asset=technical_asset
        )

        response = self.request_technical_asset_output_port_unlink(
            client, ds.data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 200, response.text

    @pytest.mark.usefixtures("admin")
    def test_remove_technical_asset_link_by_admin(self, client):
        ds = OutputPortFactory()
        technical_asset = TechnicalAssetFactory(owner=ds.data_product)
        TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, technical_asset=technical_asset
        )

        response = self.request_technical_asset_output_port_unlink(
            client, ds.data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 200

    def test_request_output_port_link_with_invalid_output_port_id(self, client):
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)
        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, self.invalid_id
        )
        assert response.status_code == 403

    def test_delete_output_port_with_technical_asset_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATASET, permissions=[Action.OUTPUT_PORT__DELETE]
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        link = TechnicalAssetOutputPortAssociationFactory(output_port=ds)
        response = client.get(
            f"/api/v2/data_products/{link.technical_asset.owner.id}/technical_assets"
        )
        assert response.status_code == 200, response.text
        assert response.json()["technical_assets"][0]["output_port_links"][0][
            "output_port_id"
        ] == str(ds.id)
        response = client.delete(
            f"/api/v2/data_products/{ds.data_product.id}/output_ports/{ds.id}"
        )
        assert response.status_code == 200
        response = client.get(
            f"/api/v2/data_products/{link.technical_asset.owner.id}/technical_assets"
        )
        assert len(response.json()["technical_assets"][0]["output_port_links"]) == 0

    def test_history_event_created_on_request_technical_asset_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK],
        )
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory(data_product=data_product)

        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 200

        history = self.get_technical_asset_history(
            client, data_product.id, technical_asset.id
        ).json()
        assert len(history["events"]) == 1

    def test_history_event_created_on_remove_technical_asset_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=ds.data_product.id
        )
        technical_asset = TechnicalAssetFactory(owner=ds.data_product)
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, technical_asset=technical_asset
        )
        owner_id = link.technical_asset.owner.id
        output_id = link.technical_asset.id

        response = self.request_technical_asset_output_port_unlink(
            client, ds.data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 200

        history = self.get_technical_asset_history(client, owner_id, output_id).json()
        assert len(history["events"]) == 1

    def test_history_event_created_on_approve_technical_asset_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )

        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.PENDING
        )
        response = self.approve_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, ds.id
        )
        assert response.status_code == 200

        history = self.get_technical_asset_history(
            client, link.technical_asset.owner.id, link.technical_asset.id
        ).json()
        assert len(history["events"]) == 1

    def test_history_event_created_on_deny_technical_asset_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()
        role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id, role_id=role.id, output_port_id=ds.id
        )
        link = TechnicalAssetOutputPortAssociationFactory(
            output_port=ds, status=DecisionStatus.PENDING
        )
        response = self.deny_link_between_technical_asset_and_output_port(
            client, ds.data_product.id, link.technical_asset.id, ds.id
        )
        assert response.status_code == 200

        history = self.get_technical_asset_history(
            client, link.technical_asset.owner.id, link.technical_asset.id
        ).json()
        assert len(history["events"]) == 1

    def test_history_event_created_on_unlink_technical_asset_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        technical_asset = TechnicalAssetFactory(owner=data_product)
        ds = OutputPortFactory(data_product=data_product)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[
                Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK,
                Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS,
            ],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )
        response = self.request_technical_asset_output_port_link(
            client, data_product.id, technical_asset.id, ds.id
        )

        assert response.status_code == 200

        response = self.request_technical_asset_output_port_unlink(
            client, data_product.id, technical_asset.id, ds.id
        )
        assert response.status_code == 200

        history = self.get_technical_asset_history(
            client, data_product.id, technical_asset.id
        ).json()
        assert len(history["events"]) == 2

    @staticmethod
    def request_technical_asset_output_port_link(
        client, data_product_id, technical_asset_id, output_port_id
    ):
        return client.post(
            f"{TECHNICAL_ASSETS_OUTPUT_PORTS_ENDPOINT.format(data_product_id, output_port_id)}/add",
            json={"technical_asset_id": f"{technical_asset_id}"},
        )

    @staticmethod
    def approve_link_between_technical_asset_and_output_port(
        client, data_product_id, technical_asset_id, output_port_id
    ):
        return client.post(
            f"{TECHNICAL_ASSETS_OUTPUT_PORTS_ENDPOINT.format(data_product_id, output_port_id)}/approve_link_request",
            json={"technical_asset_id": f"{technical_asset_id}"},
        )

    @staticmethod
    def deny_link_between_technical_asset_and_output_port(
        client, data_product_id, technical_asset_id, output_port_id
    ):
        return client.post(
            f"{TECHNICAL_ASSETS_OUTPUT_PORTS_ENDPOINT.format(data_product_id, output_port_id)}/deny_link_request",
            json={"technical_asset_id": f"{technical_asset_id}"},
        )

    @staticmethod
    def request_technical_asset_output_port_unlink(
        client, data_product_id, technical_asset_id, output_port_id
    ):
        return client.request(
            method="DELETE",
            url=f"{TECHNICAL_ASSETS_OUTPUT_PORTS_ENDPOINT.format(data_product_id, output_port_id)}/remove",
            json={"technical_asset_id": f"{technical_asset_id}"},
        )

    @staticmethod
    def get_technical_asset_history(client, data_product_id, technical_asset_id):
        return client.get(
            f"/api/v2/data_products/{data_product_id}/technical_assets/{technical_asset_id}/history"
        )
