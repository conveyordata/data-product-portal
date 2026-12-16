import uuid
from unittest.mock import patch

import pytest

from app.authorization.roles.schema import Scope
from app.core.authz import Action
from app.data_products.model import DataProductEnvironment
from app.events.enums import EventType
from app.settings import settings
from app.technical_asset_configuration.base_schema import (
    EnvironmentConfigurationError,
    EnvironmentFieldError,
)
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    EditableTechnicalAssetConfigurationFactory,
    EnvironmentFactory,
    RoleFactory,
    SizingConfigurationFactory,
    SizingTechnicalAssetConfigurationFactory,
    TechnicalAssetFactory,
    UserFactory,
)
from tests.fixtures.editable_plugin.model import NAME as EDITABLE_NAME
from tests.fixtures.sizing_plugin.schema import SizingTechnicalAssetConfiguration
from tests.webhook_util import assert_event_in_queue, assert_event_not_in_queue

ENDPOINT = "/api/v2/data_products/{}/technical_assets"


@pytest.fixture
def dev():
    return EnvironmentFactory(name="dev", acronym="dev", is_global=False)


@pytest.fixture
def prd():
    return EnvironmentFactory(name="prd", acronym="prd", is_global=False)


@pytest.fixture
def data_product(dev, prd):
    return DataProductFactory(
        id=uuid.uuid4(),
        environments=[
            DataProductEnvironment(environment=dev),
            DataProductEnvironment(environment=prd),
        ],
    )


@pytest.fixture
def member(data_product):
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(
        scope=Scope.DATA_PRODUCT,
        permissions=[
            Action.HIDDEN__DATA_PRODUCT__READ,
            Action.DATA_PRODUCT__UPDATE_TECHNICAL_ASSET,
        ],
    )
    DataProductRoleAssignmentFactory(
        identity_id=user.id, role_id=role.id, data_product_id=data_product.id
    )
    return user


@pytest.fixture
def editable_asset(data_product):
    configuration = EditableTechnicalAssetConfigurationFactory(
        path="/raw/orders",
        zone="landing",
        feature_enabled=False,
        feature_note="",
        max_requests=60,
        hidden_marker="internal",
    )
    return TechnicalAssetFactory(owner=data_product, configuration=configuration)


@pytest.fixture
def sizing_asset(data_product, dev, prd):
    configuration = SizingTechnicalAssetConfigurationFactory(path="initial")
    asset = TechnicalAssetFactory(owner=data_product, configuration=configuration)
    SizingConfigurationFactory(
        configuration_id=configuration.id,
        environment_id=dev.id,
        size="small",
        replicas=1,
        label="initial-dev",
    )
    SizingConfigurationFactory(
        configuration_id=configuration.id,
        environment_id=prd.id,
        size="medium",
        replicas=2,
        label="initial-prd",
    )
    return asset


def put_configuration(client, asset, body):
    return client.put(
        f"{ENDPOINT.format(asset.owner_id)}/{asset.id}/configuration",
        json=body,
    )


def validate_configuration(client, asset, body):
    return client.post(
        f"{ENDPOINT.format(asset.owner_id)}/{asset.id}/configuration/validate",
        json=body,
    )


def get_asset(client, asset):
    return client.get(f"{ENDPOINT.format(asset.owner_id)}/{asset.id}")


class TestUpdateTechnicalAssetConfiguration:
    def test_update_configuration__partial_shared_update_persists_records_event_and_recalculates_search(
        self, client, member, editable_asset, capture_events
    ):
        with patch(
            "app.data_products.technical_assets.service.DataProductService.recalculate_search"
        ) as mock_recalculate:
            response = put_configuration(
                client,
                editable_asset,
                {"configuration": {"feature_enabled": True, "feature_note": "enabled"}},
            )

        assert response.status_code == 200, response.text
        assert response.json() == {"id": str(editable_asset.id)}

        stored = get_asset(client, editable_asset).json()["configuration"]
        assert stored["path"] == "/raw/orders"
        assert stored["zone"] == "landing"
        assert stored["feature_enabled"] is True
        assert stored["feature_note"] == "enabled"
        assert stored["max_requests"] == 60
        assert stored["hidden_marker"] == "internal"

        assert_event_in_queue("technical_asset.event", capture_events)
        mock_recalculate.assert_called_once_with(editable_asset.owner_id)

        history = client.get(
            f"{ENDPOINT.format(editable_asset.owner_id)}/{editable_asset.id}/history"
        )
        assert history.status_code == 200
        assert any(
            event["name"] == EventType.DATA_OUTPUT_UPDATED.value
            for event in history.json()["events"]
        )

    def test_update_configuration__accepts_full_payload_with_unchanged_immutable_fields(
        self, client, member, editable_asset
    ):
        response = put_configuration(
            client,
            editable_asset,
            {
                "configuration": {
                    "name": EDITABLE_NAME,
                    "path": "/raw/orders",
                    "zone": "landing",
                    "feature_enabled": True,
                    "feature_note": "kept",
                    "max_requests": 120,
                    "hidden_marker": "internal",
                }
            },
        )

        assert response.status_code == 200, response.text
        stored = get_asset(client, editable_asset).json()["configuration"]
        assert stored["feature_note"] == "kept"
        assert stored["max_requests"] == 120

    def test_update_configuration__model_validator_clears_dependent_editable_field(
        self, client, member, editable_asset
    ):
        enable = put_configuration(
            client,
            editable_asset,
            {"configuration": {"feature_enabled": True, "feature_note": "active"}},
        )
        assert enable.status_code == 200, enable.text

        disable = put_configuration(
            client,
            editable_asset,
            {"configuration": {"feature_enabled": False}},
        )
        assert disable.status_code == 200, disable.text
        stored = get_asset(client, editable_asset).json()["configuration"]
        assert stored["feature_enabled"] is False
        assert stored["feature_note"] == ""

    def test_update_configuration__rejects_empty_body(
        self, client, member, editable_asset, capture_events
    ):
        assert put_configuration(client, editable_asset, {}).status_code == 400
        assert (
            put_configuration(client, editable_asset, {"configuration": {}}).status_code
            == 400
        )
        assert_event_not_in_queue("technical_asset.event", capture_events)

    def test_update_configuration__rejects_changing_non_editable_field(
        self, client, member, editable_asset, capture_events
    ):
        response = put_configuration(
            client,
            editable_asset,
            {"configuration": {"path": "/raw/other", "feature_enabled": True}},
        )

        assert response.status_code == 400
        assert response.json()["detail"] == [
            {
                "environment_id": None,
                "field": "path",
                "message": "Field is not editable",
            }
        ]
        stored = get_asset(client, editable_asset).json()["configuration"]
        assert stored["path"] == "/raw/orders"
        assert stored["feature_enabled"] is False
        assert_event_not_in_queue("technical_asset.event", capture_events)

    def test_update_configuration__rejects_changing_plugin_name(
        self, client, member, editable_asset
    ):
        response = put_configuration(
            client,
            editable_asset,
            {"configuration": {"name": "FakeTechnicalAssetConfiguration"}},
        )

        assert response.status_code == 400
        assert response.json()["detail"][0]["environment_id"] is None
        assert response.json()["detail"][0]["field"] == "name"

    def test_update_configuration__rejects_unknown_field(
        self, client, member, editable_asset
    ):
        response = put_configuration(
            client,
            editable_asset,
            {"configuration": {"does_not_exist": True}},
        )

        assert response.status_code == 400
        assert response.json()["detail"] == [
            {
                "environment_id": None,
                "field": "does_not_exist",
                "message": "Unknown configuration field",
            }
        ]

    def test_update_configuration__maps_field_and_model_validation_errors(
        self, client, member, editable_asset
    ):
        field_error = put_configuration(
            client,
            editable_asset,
            {"configuration": {"max_requests": 0}},
        )
        assert field_error.status_code == 400
        assert field_error.json()["detail"][0]["environment_id"] is None
        assert field_error.json()["detail"][0]["field"] == "max_requests"

        model_error = put_configuration(
            client,
            editable_asset,
            {"configuration": {"feature_enabled": True, "feature_note": "forbidden"}},
        )
        assert model_error.status_code == 400
        assert model_error.json()["detail"] == [
            {
                "environment_id": None,
                "field": None,
                "message": "feature_note cannot be 'forbidden'",
            }
        ]
        stored = get_asset(client, editable_asset).json()["configuration"]
        assert stored["feature_enabled"] is False
        assert stored["max_requests"] == 60

    def test_update_configuration__rejects_plugin_with_no_editable_fields(
        self, client, member, data_product, sizing_asset
    ):
        fake_asset = TechnicalAssetFactory(owner=data_product)

        assert (
            put_configuration(
                client, fake_asset, {"configuration": {"path": "x"}}
            ).status_code
            == 400
        )
        assert (
            put_configuration(
                client, sizing_asset, {"configuration": {"path": "x"}}
            ).status_code
            == 400
        )

    def test_update_configuration__rejects_environment_values_for_plugin_without_environment_settings(
        self, client, member, editable_asset, dev
    ):
        response = put_configuration(
            client,
            editable_asset,
            {"environment_values": {str(dev.id): {"size": "small"}}},
        )

        assert response.status_code == 400

    def test_update_configuration__combined_update_validates_shared_before_environment_hook(
        self, client, member, sizing_asset, dev, prd, monkeypatch, capture_events
    ):
        seen_paths: list[str] = []

        def check_env(self, values, context, db):
            seen_paths.append(self.path)
            if self.path == "bad-combo":
                raise EnvironmentConfigurationError(
                    [
                        EnvironmentFieldError(
                            environment_id=dev.id,
                            field="label",
                            message="Label conflicts with updated path",
                        )
                    ]
                )

        monkeypatch.setattr(
            SizingTechnicalAssetConfiguration,
            "editable_fields",
            classmethod(lambda cls: frozenset({"path"})),
        )
        monkeypatch.setattr(
            SizingTechnicalAssetConfiguration,
            "validate_environment_configuration",
            check_env,
        )

        env_payload = {
            str(dev.id): {"size": "medium", "replicas": 2, "label": "updated-dev"},
            str(prd.id): {"size": "large", "replicas": 3, "label": "updated-prd"},
        }

        rejected = put_configuration(
            client,
            sizing_asset,
            {"configuration": {"path": "bad-combo"}, "environment_values": env_payload},
        )
        assert rejected.status_code == 400
        assert rejected.json()["detail"] == [
            {
                "environment_id": str(dev.id),
                "field": "label",
                "message": "Label conflicts with updated path",
            }
        ]
        assert seen_paths == ["bad-combo"]
        assert (
            get_asset(client, sizing_asset).json()["configuration"]["path"] == "initial"
        )
        assert_event_not_in_queue("technical_asset.event", capture_events)

        accepted = put_configuration(
            client,
            sizing_asset,
            {"configuration": {"path": "updated"}, "environment_values": env_payload},
        )
        assert accepted.status_code == 200, accepted.text
        assert seen_paths == ["bad-combo", "updated"]
        refreshed = get_asset(client, sizing_asset).json()
        assert refreshed["configuration"]["path"] == "updated"
        assert refreshed["environment_values"][str(dev.id)]["size"] == "medium"
        assert_event_in_queue("technical_asset.event", capture_events)
        assert (
            sum(
                e.event_type() == "technical_asset.event"
                for e in capture_events.captured_events
            )
            == 1
        )

    def test_update_configuration__shared_only_update_still_runs_environment_validation(
        self, client, member, sizing_asset, dev, monkeypatch, capture_events
    ):
        def check_env(self, values, context, db):
            if self.path == "bad-shared":
                raise EnvironmentConfigurationError(
                    [
                        EnvironmentFieldError(
                            environment_id=dev.id,
                            field="label",
                            message="Conflicts with stored environment label",
                        )
                    ]
                )

        monkeypatch.setattr(
            SizingTechnicalAssetConfiguration,
            "editable_fields",
            classmethod(lambda cls: frozenset({"path"})),
        )
        monkeypatch.setattr(
            SizingTechnicalAssetConfiguration,
            "validate_environment_configuration",
            check_env,
        )

        response = put_configuration(
            client, sizing_asset, {"configuration": {"path": "bad-shared"}}
        )

        assert response.status_code == 400
        assert response.json()["detail"] == [
            {
                "environment_id": str(dev.id),
                "field": "label",
                "message": "Conflicts with stored environment label",
            }
        ]
        assert (
            get_asset(client, sizing_asset).json()["configuration"]["path"] == "initial"
        )
        assert_event_not_in_queue("technical_asset.event", capture_events)

    def test_update_configuration__requires_update_permission(
        self, client, editable_asset
    ):
        response = put_configuration(
            client, editable_asset, {"configuration": {"feature_enabled": True}}
        )

        assert response.status_code == 403


class TestValidateTechnicalAssetConfiguration:
    def test_validate_configuration__accepts_shared_without_saving(
        self, client, member, editable_asset, capture_events
    ):
        response = validate_configuration(
            client,
            editable_asset,
            {"configuration": {"feature_enabled": True, "feature_note": "preview"}},
        )

        assert response.status_code == 200, response.text
        stored = get_asset(client, editable_asset).json()["configuration"]
        assert stored["feature_enabled"] is False
        assert stored["feature_note"] == ""
        assert_event_not_in_queue("technical_asset.event", capture_events)

    def test_validate_configuration__rejects_empty_body_and_invalid_shared_fields(
        self, client, member, editable_asset
    ):
        assert validate_configuration(client, editable_asset, {}).status_code == 400

        invalid = validate_configuration(
            client,
            editable_asset,
            {"configuration": {"max_requests": 0}},
        )
        assert invalid.status_code == 400
        assert invalid.json()["detail"][0]["environment_id"] is None
        assert invalid.json()["detail"][0]["field"] == "max_requests"

    def test_validate_configuration__requires_update_permission(
        self, client, editable_asset
    ):
        response = validate_configuration(
            client, editable_asset, {"configuration": {"feature_enabled": True}}
        )

        assert response.status_code == 403

    def test_validate_new_configuration__runs_validate_configuration_on_default_mapping(
        self, client, data_product, monkeypatch
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[Action.DATA_PRODUCT__CREATE_TECHNICAL_ASSET],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

        def reject_bad_path(self, context, db):
            if self.path == "bad":
                raise ValueError("Invalid path for default mapping")

        monkeypatch.setattr(
            SizingTechnicalAssetConfiguration,
            "validate_configuration",
            reject_bad_path,
        )

        response = client.post(
            f"{ENDPOINT.format(data_product.id)}/configuration/validate",
            json={
                "namespace": "asset-ns",
                "technical_mapping": "default",
                "configuration": {
                    "name": SizingTechnicalAssetConfiguration.name,
                    "path": "bad",
                },
                "environment_values": {},
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "Invalid path for default mapping"
