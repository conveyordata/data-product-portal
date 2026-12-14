import pytest

from app.authorization.roles.schema import Scope
from app.core.authz import Action
from app.settings import settings
from tests.factories import (
    GlobalRoleAssignmentFactory,
    RoleFactory,
    TechnicalAssetTypeSharingFactory,
    UserFactory,
)

ENDPOINT = "/api/v2/configuration/technical_asset_sharing"
PLUGINS_ENDPOINT = "/api/v2/plugins"


@pytest.fixture
def configuration_manager():
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(
        scope=Scope.GLOBAL, permissions=[Action.GLOBAL__UPDATE_CONFIGURATION]
    )
    GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
    return user


def plugin_sharing(client, technical_asset_type: str) -> str:
    plugins = client.get(PLUGINS_ENDPOINT).json()["plugins"]
    return next(p["sharing"] for p in plugins if p["plugin"] == technical_asset_type)


class TestTechnicalAssetSharingRouter:
    @pytest.mark.usefixtures("configuration_manager")
    def test_update_technical_asset_sharing__saves_value(self, client):
        response = client.put(f"{ENDPOINT}/FakeLinkPlugin", json={"sharing": "none"})

        assert response.status_code == 200, response.text
        assert response.json() == {
            "technical_asset_type": "FakeLinkPlugin",
            "sharing": "none",
        }
        assert plugin_sharing(client, "FakeLinkPlugin") == "none"

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_technical_asset_sharing__replaces_saved_value(self, client):
        TechnicalAssetTypeSharingFactory(technical_asset_type="FakeLinkPlugin")

        response = client.put(
            f"{ENDPOINT}/FakeLinkPlugin",
            json={"sharing": "data_products_and_explorations"},
        )

        assert response.status_code == 200, response.text
        assert plugin_sharing(client, "FakeLinkPlugin") == (
            "data_products_and_explorations"
        )

    def test_update_technical_asset_sharing__needs_manage_configuration(self, client):
        response = client.put(f"{ENDPOINT}/FakeLinkPlugin", json={"sharing": "none"})

        assert response.status_code == 403, response.text
        assert plugin_sharing(client, "FakeLinkPlugin") == (
            "data_products_and_explorations"
        )

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_technical_asset_sharing__unknown_type(self, client):
        response = client.put(f"{ENDPOINT}/NotAPlugin", json={"sharing": "none"})

        assert response.status_code == 404, response.text

    @pytest.mark.usefixtures("configuration_manager")
    @pytest.mark.parametrize("sharing", ["identities", "all"])
    def test_update_technical_asset_sharing__identities_while_flag_off(
        self, client, sharing
    ):
        response = client.put(f"{ENDPOINT}/FakeLinkPlugin", json={"sharing": sharing})

        assert response.status_code == 400, response.text
        assert plugin_sharing(client, "FakeLinkPlugin") == (
            "data_products_and_explorations"
        )

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_technical_asset_sharing__identities_while_flag_on(
        self, client, monkeypatch
    ):
        monkeypatch.setattr(settings, "IDENTITY_CONSUMPTION_ENABLED", True)

        response = client.put(
            f"{ENDPOINT}/FakeLinkPlugin", json={"sharing": "identities"}
        )

        assert response.status_code == 200, response.text
        assert plugin_sharing(client, "FakeLinkPlugin") == "identities"

    @pytest.mark.parametrize("enabled", [False, True])
    def test_is_identity_consumption_enabled__reports_flag(
        self, client, monkeypatch, enabled
    ):
        monkeypatch.setattr(settings, "IDENTITY_CONSUMPTION_ENABLED", enabled)

        response = client.get(f"{ENDPOINT}/identity_consumption_enabled")

        assert response.status_code == 200, response.text
        assert response.json() == {"enabled": enabled}
