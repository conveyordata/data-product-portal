import re
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.configuration.environments.model import Environment
from app.configuration.environments.platform_service_configurations.schemas import (
    BigQueryConfig,
)
from app.data_products.technical_assets.model import TechnicalAsset
from app.technical_asset_configuration.base_model import TechnicalAssetConfiguration
from portal_plugins.bigquery.model import (
    BigQueryTechnicalAssetConfiguration as BigQueryModel,
)
from portal_plugins.bigquery.schema import BigQueryTechnicalAssetConfiguration
from portal_plugins.bigquery.settings import Settings, settings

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
    Environment.__table__.create(engine)
    with Session(engine) as session:
        session.add_all(
            Environment(name=name, acronym=name, context="") for name in ("dev", "prd")
        )
        session.commit()
        yield session


@pytest.fixture
def data_product_format(monkeypatch):
    monkeypatch.setattr(
        settings, "BIGQUERY_DATA_PRODUCT_DATASET_FORMAT", "{data_product}_{environment}"
    )


def render(config, plugin_context, template=METADATA.result_string_template, **context):
    return config.render_template(template, plugin_context=plugin_context, **context)


def own(dataset_id):
    return BigQueryTechnicalAssetConfiguration(
        dataset_naming="own", dataset_id=dataset_id
    )


def store(db, owner_id, dataset_id):
    configuration_id = uuid4()
    db.add(
        BigQueryModel(id=configuration_id, dataset_naming="own", dataset_id=dataset_id)
    )
    db.add(
        TechnicalAsset(id=uuid4(), owner_id=owner_id, configuration_id=configuration_id)
    )
    db.commit()


def test_validate_configuration__stores_the_dataset_the_preview_shows(
    plugin_context, db
):
    plugin_context.data_product.namespace = "_sales-eu"
    plugin_context.technical_asset.namespace = "raw.v1@x"
    config = BigQueryTechnicalAssetConfiguration(dataset_id="left_over")
    preview = render(config, plugin_context)

    config.validate_configuration(plugin_context, db)

    assert config.dataset_id == preview == "sales_eu__{environment}__raw_v1_x"


def test_validate_configuration__uses_the_format_of_the_installation(
    plugin_context, db, monkeypatch, data_product_format
):
    monkeypatch.setattr(
        settings, "BIGQUERY_DATASET_FORMAT", "{data_product}_{asset}_{environment}"
    )
    names = []
    for naming in ("asset", "data_product"):
        config = BigQueryTechnicalAssetConfiguration(dataset_naming=naming)
        config.validate_configuration(plugin_context, db)
        names.append(config.dataset_id)

    assert names == ["customer360_orders_{environment}", "customer360_{environment}"]


def test_validate_configuration__rejects_data_product_naming_without_a_format(
    plugin_context, db
):
    config = BigQueryTechnicalAssetConfiguration(dataset_naming="data_product")

    with pytest.raises(ValueError, match="not enabled"):
        config.validate_configuration(plugin_context, db)


def test_validate_configuration__requires_an_own_name(plugin_context, db):
    with pytest.raises(ValueError, match="Fill in the dataset"):
        own("").validate_configuration(plugin_context, db)


def test_validate_configuration__rejects_a_namespace_without_letters(
    plugin_context, db
):
    plugin_context.technical_asset.namespace = "-"

    with pytest.raises(ValueError, match="choose your own name"):
        BigQueryTechnicalAssetConfiguration().validate_configuration(plugin_context, db)


@pytest.mark.parametrize("same_data_product", [True, False])
@pytest.mark.parametrize(
    ("stored", "reported"),
    [
        ("customer360__{environment}__orders", "customer360__{environment}__orders"),
        ("customer360__prd__orders", "customer360__prd__orders"),
    ],
)
def test_validate_configuration__rejects_a_generated_dataset_in_use(
    plugin_context, db, same_data_product, stored, reported
):
    store(db, plugin_context.data_product.id if same_data_product else uuid4(), stored)

    with pytest.raises(ValueError, match=f"'{re.escape(reported)}' is already used"):
        BigQueryTechnicalAssetConfiguration().validate_configuration(plugin_context, db)


@pytest.mark.parametrize(
    "check", ["validate_configuration", "validate_custom_configuration"]
)
def test_own_name__is_shared_only_within_the_data_product(plugin_context, db, check):
    store(db, plugin_context.data_product.id, "sales_{environment}")
    store(db, uuid4(), "finance_{environment}")

    getattr(own("sales_prd"), check)(plugin_context, db)

    with pytest.raises(ValueError, match="'finance_prd' is already used"):
        getattr(own("finance_prd"), check)(plugin_context, db)


@pytest.mark.parametrize(
    "dataset_id", ["sales-raw", "project.sales", "sales raw", "sales_{asset}"]
)
def test_dataset_id__rejects_what_bigquery_does_not_allow(dataset_id):
    with pytest.raises(ValidationError, match="letters, numbers and underscores"):
        own(dataset_id)


def test_dataset_naming__rejects_an_unknown_value():
    with pytest.raises(ValidationError):
        BigQueryTechnicalAssetConfiguration(dataset_naming="other")


@pytest.mark.parametrize(
    ("platform_config", "expected"),
    [
        ({"project_id": "my-project"}, "my-project.old__azure_prd__name"),
        ({}, "old__azure_prd__name"),
    ],
)
def test_technical_info__shows_the_stored_name_of_the_environment(
    plugin_context, platform_config, expected
):
    plugin_context.technical_asset.id = uuid4()

    info = render(
        BigQueryTechnicalAssetConfiguration(dataset_id="old__{environment}__name"),
        plugin_context,
        METADATA.technical_info_template,
        environment="Azure-prd",
        platform_config=platform_config,
        **BigQueryConfig(identifier="default", location="EU").model_dump(),
    )

    assert info == expected


def test_render_template__passes_on_the_placeholders_of_every_plugin(plugin_context):
    info = render(
        own("sales"),
        plugin_context,
        "{environment}/{platform_config[project_id]}/{dataset_id}",
        environment="dev",
        platform_config={"project_id": "my-project"},
    )

    assert info == "dev/my-project/sales"


def test_get_ui_metadata__untouched_form_is_a_valid_configuration():
    naming, dataset = BigQueryTechnicalAssetConfiguration.get_ui_metadata(db=None)

    BigQueryTechnicalAssetConfiguration(
        dataset_naming=naming.radio.initial_value,
        dataset_id=dataset.string.initial_value,
    )
    assert [o.value for o in naming.radio.options] == ["asset", "own"]


def test_get_ui_metadata__offers_data_product_naming_with_a_format(data_product_format):
    naming, _ = BigQueryTechnicalAssetConfiguration.get_ui_metadata(db=None)

    assert [o.value for o in naming.radio.options] == ["asset", "data_product", "own"]


@pytest.mark.parametrize(
    "formats",
    [
        {"BIGQUERY_DATASET_FORMAT": "{data_product}_{environment}"},
        {"BIGQUERY_DATASET_FORMAT": "{data_product}_{asset}_{domain}"},
        {"BIGQUERY_DATA_PRODUCT_DATASET_FORMAT": "{environment}"},
    ],
)
def test_settings__reject_a_format_with_the_wrong_placeholders(formats):
    with pytest.raises(ValidationError, match="must contain"):
        Settings(**formats)
