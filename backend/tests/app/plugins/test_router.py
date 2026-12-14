import pytest
from fastapi.testclient import TestClient

from app.authorization.roles.schema import Scope
from app.core.authz.actions import AuthorizationAction as Action
from app.data_products.technical_assets.enums import TechnicalMapping
from app.settings import settings
from app.technical_asset_configuration.schema_request import (
    RenderTechnicalAssetAccessPathRequest,
)
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    RoleFactory,
    TechnicalAssetTypeSharingFactory,
    UserFactory,
)
from tests.factories.platform_service import PlatformServiceFactory
from tests.fixtures.fake_plugin.schema import (
    FakeLinkPlugin,
    FakeTechnicalAssetConfiguration,
)

ENDPOINT = "/api/v2/plugins"


class TestPluginEndpoints:
    def test_list_plugins(self, client: TestClient):
        response = client.get(ENDPOINT)

        assert response.status_code == 200
        data = response.json()

        assert "plugins" in data
        assert isinstance(data["plugins"], list)
        assert len(data["plugins"]) == 3

        for plugin in data["plugins"]:
            assert "plugin" in plugin
            assert "platform" in plugin
            assert "display_name" in plugin
            assert "icon_name" in plugin
            assert "ui_metadata" in plugin
            assert "result_label" in plugin
            assert "result_tooltip" in plugin
            assert isinstance(plugin["ui_metadata"], list)

    def test_list_plugins__sharing_defaults_to_data_products_and_explorations(
        self, client: TestClient
    ):
        TechnicalAssetTypeSharingFactory(
            technical_asset_type="FakeTechnicalAssetConfiguration", sharing="none"
        )

        response = client.get(ENDPOINT)

        assert response.status_code == 200
        sharing = {p["plugin"]: p["sharing"] for p in response.json()["plugins"]}
        assert sharing == {
            "FakeTechnicalAssetConfiguration": "none",
            "FakeLinkPlugin": "data_products_and_explorations",
            "SizingTechnicalAssetConfiguration": "data_products_and_explorations",
        }

    @pytest.mark.parametrize(
        ("saved", "flag_off", "flag_on"),
        [
            ("identities", "none", "identities"),
            ("all", "data_products_and_explorations", "all"),
        ],
    )
    def test_list_plugins__sharing_drops_identities_while_flag_off(
        self, client: TestClient, monkeypatch, saved, flag_off, flag_on
    ):
        TechnicalAssetTypeSharingFactory(
            technical_asset_type="FakeTechnicalAssetConfiguration", sharing=saved
        )

        def fake_plugin_sharing() -> str:
            plugins = client.get(ENDPOINT).json()["plugins"]
            return next(
                p["sharing"]
                for p in plugins
                if p["plugin"] == "FakeTechnicalAssetConfiguration"
            )

        assert fake_plugin_sharing() == flag_off
        monkeypatch.setattr(settings, "IDENTITY_CONSUMPTION_ENABLED", True)
        assert fake_plugin_sharing() == flag_on

    def test_list_plugins__exposes_namespace_length_override(self, client, monkeypatch):
        monkeypatch.setattr(
            FakeTechnicalAssetConfiguration,
            "_platform_metadata",
            FakeTechnicalAssetConfiguration.get_platform_metadata().model_copy(
                update={"namespace_max_length": 24}
            ),
        )

        response = client.get(ENDPOINT)

        assert response.status_code == 200
        limits = {
            p["plugin"]: p["namespace_max_length"] for p in response.json()["plugins"]
        }
        assert limits == {
            "FakeTechnicalAssetConfiguration": 24,
            "FakeLinkPlugin": settings.NAMESPACE_MAX_LENGTH,
            "SizingTechnicalAssetConfiguration": settings.NAMESPACE_MAX_LENGTH,
        }

    def test_list_plugins_includes_expected_platforms(self, client: TestClient):
        """Test that all expected plugins are in the list"""
        response = client.get(ENDPOINT)

        assert response.status_code == 200
        data = response.json()

        plugin_names = {p["plugin"] for p in data["plugins"]}
        assert plugin_names == {
            "FakeTechnicalAssetConfiguration",
            "FakeLinkPlugin",
            "SizingTechnicalAssetConfiguration",
        }

    def test_get_plugin_form_by_name_returns_correct_plugin(self, client: TestClient):
        """Test GET /v2/plugins/{plugin_name}/form returns specific plugin"""
        response = client.get(f"{ENDPOINT}/FakeTechnicalAssetConfiguration/form")

        assert response.status_code == 200
        data = response.json()

        assert data["plugin"] == "FakeTechnicalAssetConfiguration"
        assert data["platform"] == "fake"
        assert data["display_name"] == "Fake"
        assert data["icon_name"] == "icon.svg"
        assert "ui_metadata" in data
        assert isinstance(data["ui_metadata"], list)

    def test_get_plugin_form_includes_all_fields(self, client: TestClient):
        """Test that plugin form includes all expected fields"""
        response = client.get(f"{ENDPOINT}/FakeTechnicalAssetConfiguration/form")
        assert response.status_code == 200

        data = response.json()
        assert data["plugin"] == "FakeTechnicalAssetConfiguration"

        field_names = {field["name"] for field in data["ui_metadata"]}
        assert field_names == {"path", "granular", "table"}

    def test_get_plugin_form_with_invalid_name_returns_404(self, client: TestClient):
        """Test GET /v2/plugins/{plugin_name}/form with invalid name returns 404"""
        response = client.get(f"{ENDPOINT}/NonExistentPlugin/form")
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data
        assert "NonExistentPlugin" in data["detail"]
        assert "not found" in data["detail"].lower()

    def test_get_plugin_form_for_each_available_plugin(self, client: TestClient):
        """Test that each plugin from list can be retrieved individually"""
        list_response = client.get(ENDPOINT)
        assert list_response.status_code == 200

        # Test each plugin can be retrieved
        plugins = list_response.json()["plugins"]
        for plugin in plugins:
            plugin_name = plugin["plugin"]
            form_response = client.get(f"{ENDPOINT}/{plugin_name}/form")

            assert form_response.status_code == 200
            form_data = form_response.json()
            assert form_data["plugin"] == plugin_name
            assert form_data["platform"] == plugin["platform"]
            assert form_data["display_name"] == plugin["display_name"]

    def test_plugin_form_has_field_dependencies(self, client: TestClient):
        """Test that plugin forms with dependencies include them correctly"""
        response = client.get(f"{ENDPOINT}/FakeTechnicalAssetConfiguration/form")
        assert response.status_code == 200

        # Find the table field which depends on granular
        data = response.json()
        table_field = next(
            (f for f in data["ui_metadata"] if f["name"] == "table"), None
        )
        assert table_field is not None

        assert "depends_on" in table_field
        if table_field["depends_on"] is not None:
            assert "field_name" in table_field["depends_on"][0]
            assert "value" in table_field["depends_on"][0]
            assert table_field["depends_on"][0]["field_name"] == "granular"


class TestPlatformTilesEndpoint:
    """Test platform tiles endpoint"""

    def test_get_platform_tiles_returns_correct_structure(self, client: TestClient):
        """Test GET /v2/technical_assets/platform-tiles returns correct structure"""
        response = client.get(f"{ENDPOINT}/platform-tiles")
        assert response.status_code == 200

        data = response.json()
        assert "platform_tiles" in data
        assert isinstance(data["platform_tiles"], list)

    def test_get_platform_tiles_includes_configured_platforms(self, client: TestClient):
        """Test that only configured platforms are included in tiles"""
        response = client.get(f"{ENDPOINT}/platform-tiles")
        assert response.status_code == 200

        data = response.json()
        tiles = data["platform_tiles"]
        assert len(tiles) > 0

        # Verify tiles have required fields
        for tile in tiles:
            assert "label" in tile
            assert "value" in tile
            assert "icon_name" in tile
            assert "has_config" in tile
            if tile["has_config"]:
                assert isinstance(tile["has_config"], bool)

    def test_get_platform_tiles_organizes_hierarchy(self, client: TestClient):
        """Test that platform tiles are organized in parent-child hierarchy"""
        response = client.get(f"{ENDPOINT}/platform-tiles")
        assert response.status_code == 200

        data = response.json()
        tiles = data["platform_tiles"]

        cloud_tile = next(t for t in tiles if t["value"] == "cloud")
        assert [child["value"] for child in cloud_tile["children"]] == ["fake"]
        for child in cloud_tile["children"]:
            assert "label" in child
            assert "value" in child
            assert "icon_name" in child

    def test_get_platform_tiles_has_environments_flag(self, client: TestClient):
        """Test that tiles have has_environments flag for parent platforms"""
        response = client.get(f"{ENDPOINT}/platform-tiles")
        assert response.status_code == 200

        data = response.json()
        tiles = data["platform_tiles"]

        cloud_tile = next(t for t in tiles if t["value"] == "cloud")
        assert cloud_tile["has_environments"] is True
        link_tile = next(t for t in tiles if t["value"] == "fake-link")
        assert link_tile["has_environments"] is False

    def test_render_technical_asset_access_path(self, client: TestClient):
        service = PlatformServiceFactory(
            result_string_template=(
                "{domain.name}/{data_product.namespace}/"
                "{technical_asset.namespace}/{path}/{table}"
            )
        )
        data_product = DataProductFactory(namespace="customer360")
        self._allow_creating_technical_assets(data_product)

        response = client.post(
            f"{ENDPOINT}/render_technical_asset_access_path",
            json=self._render_request(service, data_product),
        )
        assert response.status_code == 200, response.text
        assert (
            response.json()["technical_asset_access_path"]
            == f"{data_product.domain.name}/customer360/orders/path/table"
        )

    def test_render_technical_asset_access_path__forbidden_without_create_technical_asset(
        self, client: TestClient
    ):
        service = PlatformServiceFactory(result_string_template="{path}")
        data_product = DataProductFactory()
        UserFactory(external_id=settings.DEFAULT_USERNAME)

        response = client.post(
            f"{ENDPOINT}/render_technical_asset_access_path",
            json=self._render_request(service, data_product),
        )
        assert response.status_code == 403

    @staticmethod
    def _allow_creating_technical_assets(data_product) -> None:
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__CREATE_TECHNICAL_ASSET],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

    @staticmethod
    def _render_request(service, data_product) -> dict:
        return RenderTechnicalAssetAccessPathRequest(
            platform_id=service.platform.id,
            service_id=service.id,
            data_product_id=data_product.id,
            namespace="orders",
            technical_mapping=TechnicalMapping.Default,
            configuration=FakeTechnicalAssetConfiguration(path="path", table="table"),
        ).model_dump(mode="json")


class TestLinkPluginEndToEnd:
    def test_link_tile_and_url_via_existing_endpoints(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__READ_INTEGRATIONS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

        tiles_response = client.get(f"{ENDPOINT}/platform-tiles")
        assert tiles_response.status_code == 200
        tile = next(
            t
            for t in tiles_response.json()["platform_tiles"]
            if t["value"] == "fake-link"
        )
        assert tile["icon_data_uri"].startswith("data:image/svg+xml;base64,")

        url_response = client.get(f"{ENDPOINT}/fake-link/url?id={data_product.id}")
        assert url_response.status_code == 200
        assert url_response.json()["url"] == f"https://example.com/{data_product.id}"

    @pytest.fixture
    def link_plugin_under_cloud(self, monkeypatch):
        monkeypatch.setattr(
            FakeLinkPlugin,
            "_platform_metadata",
            FakeLinkPlugin.get_platform_metadata().model_copy(
                update={"parent_platform": "cloud"}
            ),
        )

    @pytest.fixture
    def other_url_under_cloud(self, monkeypatch):
        monkeypatch.setattr(
            FakeTechnicalAssetConfiguration,
            "get_url",
            classmethod(lambda cls, id, db, actor, environment=None: "other"),
        )

    @staticmethod
    def _readable_data_product():
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__READ_INTEGRATIONS],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )
        return data_product

    @pytest.mark.usefixtures("link_plugin_under_cloud")
    def test_get_plugin_url__parent_platform_skips_child_without_url(self, client):
        data_product = self._readable_data_product()

        response = client.get(f"{ENDPOINT}/cloud/url?id={data_product.id}")

        assert response.status_code == 200, response.text
        assert response.json()["url"] == f"https://example.com/{data_product.id}"

    @pytest.mark.usefixtures("link_plugin_under_cloud", "other_url_under_cloud")
    def test_get_plugin_url__parent_platform_children_with_different_urls(self, client):
        data_product = self._readable_data_product()

        response = client.get(f"{ENDPOINT}/cloud/url?id={data_product.id}")

        assert response.status_code == 500
        assert "FakeLinkPlugin" in response.json()["detail"]

    @pytest.mark.usefixtures("link_plugin_under_cloud", "other_url_under_cloud")
    def test_get_plugin_url__parent_platform_ignores_disabled_child(
        self, client, monkeypatch
    ):
        monkeypatch.setattr(settings, "ENABLED_PLUGINS", ["FakeLinkPlugin"])
        data_product = self._readable_data_product()

        response = client.get(f"{ENDPOINT}/cloud/url?id={data_product.id}")

        assert response.status_code == 200, response.text
        assert response.json()["url"] == f"https://example.com/{data_product.id}"
