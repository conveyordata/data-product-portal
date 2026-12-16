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
    return next(
        p["shareable_with"] for p in plugins if p["plugin"] == technical_asset_type
    )


class TestTechnicalAssetSharingRouter:
    @pytest.mark.usefixtures("configuration_manager")
    def test_update_technical_asset_sharing__saves_value(self, client):
        response = client.put(
            f"{ENDPOINT}/FakeLinkPlugin", json={"shareable_with": "none"}
        )

        assert response.status_code == 200, response.text
        assert response.json() == {
            "technical_asset_type": "FakeLinkPlugin",
            "shareable_with": "none",
        }
        assert plugin_sharing(client, "FakeLinkPlugin") == "none"

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_technical_asset_sharing__replaces_saved_value(self, client):
        TechnicalAssetTypeSharingFactory(technical_asset_type="FakeLinkPlugin")

        response = client.put(
            f"{ENDPOINT}/FakeLinkPlugin",
            json={"shareable_with": "data_products_and_explorations"},
        )

        assert response.status_code == 200, response.text
        assert plugin_sharing(client, "FakeLinkPlugin") == (
            "data_products_and_explorations"
        )

    def test_update_technical_asset_sharing__needs_manage_configuration(self, client):
        response = client.put(
            f"{ENDPOINT}/FakeLinkPlugin", json={"shareable_with": "none"}
        )

        assert response.status_code == 403, response.text
        assert plugin_sharing(client, "FakeLinkPlugin") == "all"

    @pytest.mark.usefixtures("configuration_manager")
    def test_update_technical_asset_sharing__unknown_type(self, client):
        response = client.put(f"{ENDPOINT}/NotAPlugin", json={"shareable_with": "none"})

        assert response.status_code == 404, response.text

    @pytest.mark.usefixtures("configuration_manager")
    @pytest.mark.parametrize("sharing", ["identities", "all"])
    def test_update_technical_asset_sharing__saves_identity_values(
        self, client, sharing
    ):
        response = client.put(
            f"{ENDPOINT}/FakeLinkPlugin", json={"shareable_with": sharing}
        )

        assert response.status_code == 200, response.text
        assert plugin_sharing(client, "FakeLinkPlugin") == sharing
