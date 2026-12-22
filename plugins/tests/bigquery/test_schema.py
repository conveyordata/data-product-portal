from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.configuration.environments.platform_service_configurations.schemas import (
    BigQueryConfig,
)
from app.data_products.technical_assets.enums import TechnicalMapping
from app.data_products.technical_assets.model import TechnicalAsset
from app.technical_asset_configuration.base_model import TechnicalAssetConfiguration
from portal_plugins.bigquery.model import (
    BigQueryTechnicalAssetConfiguration as BigQueryModel,
)
from portal_plugins.bigquery.schema import BigQueryTechnicalAssetConfiguration

METADATA = BigQueryTechnicalAssetConfiguration.get_platform_metadata()


@pytest.fixture
def db():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def add_postgres_functions(connection, _):
        connection.create_function("hashtext", 1, hash)
        connection.create_function("pg_advisory_xact_lock", 1, lambda key: None)

    TechnicalAsset.__table__.create(engine)
    TechnicalAssetConfiguration.__table__.create(engine)
    BigQueryModel.__table__.create(engine)
    with Session(engine) as session:
        yield session


def render(config, plugin_context, template=METADATA.result_string_template, **context):
    return config.render_template(template, plugin_context=plugin_context, **context)


def test_validate_configuration__stores_the_dataset_the_preview_shows(
    plugin_context, db
):
    plugin_context.data_product.namespace = "sales-eu"
    plugin_context.technical_asset.namespace = "raw.v1@x"
    config = BigQueryTechnicalAssetConfiguration()
    preview = render(config, plugin_context)

    config.validate_configuration(plugin_context, db)

    assert config.dataset_id == preview == "sales_eu__raw_v1_x"


def test_validate_configuration__keeps_a_dataset_of_the_data_product(
    plugin_context, db
):
    config = BigQueryTechnicalAssetConfiguration(dataset_id="customer360__shared")

    config.validate_configuration(plugin_context, db)

    assert config.dataset_id == "customer360__shared"


@pytest.mark.parametrize("dataset_id", ["finance__raw", "customer360_eu__raw"])
def test_validate_configuration__rejects_a_dataset_outside_the_data_product(
    plugin_context, dataset_id
):
    config = BigQueryTechnicalAssetConfiguration(dataset_id=dataset_id)

    with pytest.raises(ValueError, match="must start with 'customer360__'"):
        config.validate_configuration(plugin_context, db=None)


def test_validate_custom_configuration__requires_a_dataset(plugin_context, db):
    plugin_context.technical_asset.technical_mapping = TechnicalMapping.Custom
    config = BigQueryTechnicalAssetConfiguration()

    assert render(config, plugin_context) == ""
    with pytest.raises(ValueError, match="Fill in the dataset"):
        config.validate_custom_configuration(plugin_context, db)

    BigQueryTechnicalAssetConfiguration(
        dataset_id="legacy"
    ).validate_custom_configuration(plugin_context, db)


def store(db, owner_id, dataset_id):
    configuration_id = uuid4()
    db.add(BigQueryModel(id=configuration_id, dataset_id=dataset_id))
    db.add(
        TechnicalAsset(id=uuid4(), owner_id=owner_id, configuration_id=configuration_id)
    )
    db.commit()


@pytest.mark.parametrize("same_data_product", [True, False])
def test_validate_configuration__rejects_a_generated_dataset_in_use(
    plugin_context, db, same_data_product
):
    owner_id = plugin_context.data_product.id if same_data_product else uuid4()
    store(db, owner_id, "customer360__raw_v1")
    plugin_context.technical_asset.namespace = "raw-v1"

    with pytest.raises(ValueError, match="already used by another Technical Asset"):
        BigQueryTechnicalAssetConfiguration().validate_configuration(plugin_context, db)


@pytest.mark.parametrize(
    "check", ["validate_configuration", "validate_custom_configuration"]
)
def test_filled_in_dataset__is_shared_only_within_the_data_product(
    plugin_context, db, check
):
    store(db, plugin_context.data_product.id, "customer360__own")
    store(db, uuid4(), "customer360__other")

    own = BigQueryTechnicalAssetConfiguration(dataset_id="customer360__own")
    getattr(own, check)(plugin_context, db)

    other = BigQueryTechnicalAssetConfiguration(dataset_id="customer360__other")
    with pytest.raises(ValueError, match="already used by another Technical Asset"):
        getattr(other, check)(plugin_context, db)


def test_validate_configuration__does_not_generate_a_hidden_dataset(plugin_context, db):
    plugin_context.data_product.namespace = "_internal"
    config = BigQueryTechnicalAssetConfiguration()

    config.validate_configuration(plugin_context, db)

    assert config.dataset_id == "internal__orders"


@pytest.mark.parametrize("dataset_id", ["sales-raw", "project.sales", "sales raw"])
def test_dataset_id__rejects_characters_bigquery_does_not_allow(dataset_id):
    with pytest.raises(ValidationError, match="letters, numbers and underscores"):
        BigQueryTechnicalAssetConfiguration(dataset_id=dataset_id)


@pytest.mark.parametrize(
    ("platform_config", "expected"),
    [
        ({"project_id": "my-project-dev"}, "my-project-dev.customer360__orders"),
        ({}, "customer360__orders"),
    ],
)
def test_technical_info__shows_the_project_when_configured(
    plugin_context, platform_config, expected
):
    info = render(
        BigQueryTechnicalAssetConfiguration(),
        plugin_context,
        METADATA.technical_info_template,
        environment="dev",
        platform_config=platform_config,
        **BigQueryConfig(identifier="default", location="EU").model_dump(),
    )

    assert info == expected


def test_get_ui_metadata__untouched_form_is_a_valid_configuration():
    [field] = BigQueryTechnicalAssetConfiguration.get_ui_metadata(db=None)

    BigQueryTechnicalAssetConfiguration(**{field.name: field.string.initial_value})
