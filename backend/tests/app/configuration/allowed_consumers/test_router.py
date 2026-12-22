import pytest

from app.authorization.roles.schema import Scope
from app.core.authz import Action
from app.settings import settings
from tests.factories import (
    GlobalRoleAssignmentFactory,
    RoleFactory,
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
