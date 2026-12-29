from datetime import date, timedelta

import pytest

from app.abstract_data_product.input_ports.enums import (
    InputPortRequestDecision,
    InputPortStatus,
)
from app.authorization.roles.schema import Scope
from app.core.authz import Action
from app.settings import settings
from tests.factories import (
    DataProductFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    InputPortFactory,
    InputPortRequestFactory,
    RoleFactory,
    TechnicalAssetOutputPortAssociationFactory,
    TechnicalAssetTypeAllowedConsumersFactory,
    UserFactory,
)

ENDPOINT = "/api/v2/configuration/allowed_consumers"
PLUGINS_ENDPOINT = "/api/v2/plugins"


@pytest.fixture
def configuration_manager():
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(
        scope=Scope.GLOBAL, permissions=[Action.GLOBAL__UPDATE_CONFIGURATION]
    )
    GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
    return user


def plugin_allowed_consumers(client, technical_asset_type: str) -> str:
    plugins = client.get(PLUGINS_ENDPOINT).json()["plugins"]
    return next(
        p["allowed_consumers"] for p in plugins if p["plugin"] == technical_asset_type
    )


class TestAllowedConsumersRouter:
    @pytest.mark.usefixtures("configuration_manager")
    def test_update_allowed_consumers__saves_value(self, client):
        response = client.put(
            f"{ENDPOINT}/FakeLinkPlugin", json={"allowed_consumers": "none"}
        )

        assert response.status_code == 200, response.text
        assert response.json() == {
            "technical_asset_type": "FakeLinkPlugin",
            "allowed_consumers": "none",
        }
        assert plugin_allowed_consumers(client, "FakeLinkPlugin") == "none"

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_allowed_consumers__replaces_saved_value(self, client):
        TechnicalAssetTypeAllowedConsumersFactory(technical_asset_type="FakeLinkPlugin")

        response = client.put(
            f"{ENDPOINT}/FakeLinkPlugin",
            json={"allowed_consumers": "data_products_and_explorations"},
        )

        assert response.status_code == 200, response.text
        assert plugin_allowed_consumers(client, "FakeLinkPlugin") == (
            "data_products_and_explorations"
        )

    def test_update_allowed_consumers__needs_manage_configuration(self, client):
        response = client.put(
            f"{ENDPOINT}/FakeLinkPlugin", json={"allowed_consumers": "none"}
        )

        assert response.status_code == 403, response.text
        assert plugin_allowed_consumers(client, "FakeLinkPlugin") == "all"

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_allowed_consumers__unknown_type(self, client):
        response = client.put(
            f"{ENDPOINT}/NotAPlugin", json={"allowed_consumers": "none"}
        )

        assert response.status_code == 404, response.text

    @pytest.mark.usefixtures("configuration_manager")
    @pytest.mark.parametrize("allowed_consumers", ["identities", "all"])
    def test_update_allowed_consumers__saves_identity_values(
        self, client, allowed_consumers
    ):
        response = client.put(
            f"{ENDPOINT}/FakeLinkPlugin", json={"allowed_consumers": allowed_consumers}
        )

        assert response.status_code == 200, response.text
        assert plugin_allowed_consumers(client, "FakeLinkPlugin") == allowed_consumers

    @staticmethod
    def _output_port_with_fake_technical_asset(consumer_status: InputPortStatus):
        link = TechnicalAssetOutputPortAssociationFactory()
        InputPortFactory(
            output_port=link.output_port,
            consuming_abstract_data_product=DataProductFactory(name="Consumer"),
            status=consumer_status,
        )

    @pytest.mark.usefixtures("configuration_manager")
    @pytest.mark.parametrize("allowed_consumers", ["identities", "none"])
    def test_update_allowed_consumers__cuts_off_consumers(
        self, client, allowed_consumers
    ):
        self._output_port_with_fake_technical_asset(InputPortStatus.APPROVED)

        response = client.put(
            f"{ENDPOINT}/FakeTechnicalAssetConfiguration",
            json={"allowed_consumers": allowed_consumers},
        )

        assert response.status_code == 409, response.text
        assert response.json()["detail"] == (
            "This would cut off current consumers: Consumer"
        )
        assert (
            plugin_allowed_consumers(client, "FakeTechnicalAssetConfiguration") == "all"
        )

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_allowed_consumers__keeps_consumers(self, client):
        self._output_port_with_fake_technical_asset(InputPortStatus.PENDING)

        response = client.put(
            f"{ENDPOINT}/FakeTechnicalAssetConfiguration",
            json={"allowed_consumers": "data_products_and_explorations"},
        )

        assert response.status_code == 200, response.text

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_allowed_consumers__counts_pending_renewal_of_expired_access(
        self, client
    ):
        link = TechnicalAssetOutputPortAssociationFactory()
        input_port = InputPortFactory(
            output_port=link.output_port,
            consuming_abstract_data_product=DataProductFactory(name="Renewing"),
            status=InputPortStatus.EXPIRED,
            request__valid_until=date.today() - timedelta(days=1),
        )
        InputPortRequestFactory(
            input_port=input_port, decision=InputPortRequestDecision.PENDING
        )

        response = client.put(
            f"{ENDPOINT}/FakeTechnicalAssetConfiguration",
            json={"allowed_consumers": "none"},
        )

        assert response.status_code == 409, response.text
        assert response.json()["detail"] == (
            "This would cut off current consumers: Renewing"
        )

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_allowed_consumers__former_consumers_dont_count(self, client):
        self._output_port_with_fake_technical_asset(InputPortStatus.REVOKED)

        response = client.put(
            f"{ENDPOINT}/FakeTechnicalAssetConfiguration",
            json={"allowed_consumers": "none"},
        )

        assert response.status_code == 200, response.text

    @staticmethod
    def _output_port_with_identity_consumers():
        link = TechnicalAssetOutputPortAssociationFactory()
        InputPortFactory(
            output_port=link.output_port,
            consuming_abstract_data_product=None,
            consuming_identity=UserFactory(first_name="Jane", last_name="Doe"),
        )
        InputPortFactory(
            output_port=link.output_port,
            consuming_abstract_data_product=None,
            consuming_identity=GroupFactory(display_name="Account managers"),
            status=InputPortStatus.PENDING,
        )

    @pytest.mark.usefixtures("configuration_manager")
    @pytest.mark.parametrize(
        "allowed_consumers", ["data_products_and_explorations", "none"]
    )
    def test_update_allowed_consumers__cuts_off_users_and_groups(
        self, client, allowed_consumers
    ):
        self._output_port_with_identity_consumers()

        response = client.put(
            f"{ENDPOINT}/FakeTechnicalAssetConfiguration",
            json={"allowed_consumers": allowed_consumers},
        )

        assert response.status_code == 409, response.text
        assert response.json()["detail"] == (
            "This would cut off current consumers: Account managers, Jane Doe"
        )

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_allowed_consumers__keeps_users_and_groups(self, client):
        self._output_port_with_identity_consumers()

        response = client.put(
            f"{ENDPOINT}/FakeTechnicalAssetConfiguration",
            json={"allowed_consumers": "identities"},
        )

        assert response.status_code == 200, response.text
