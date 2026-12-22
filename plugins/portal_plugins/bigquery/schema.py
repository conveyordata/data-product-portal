import re
from enum import Enum
from typing import ClassVar, Optional, Sequence

from pydantic import field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.configuration.environments.platform_service_configurations.schemas import (
    BigQueryConfig,
)
from app.configuration.environments.model import Environment
from app.core.gcp.get_url import get_gcp_plugin_url
from app.data_products.technical_assets.model import TechnicalAsset
from app.database.database import UNFILTERED
from app.technical_asset_configuration.base_schema import (
    FieldDependency,
    PlatformMetadata,
    PluginContext,
    SelectOption,
    TechnicalAssetPlugin,
    UIElementMetadata,
    UIElementRadio,
    UIElementString,
)
from app.technical_asset_configuration.enums import UIElementType
from portal_plugins.bigquery.model import (
    NAME,
)
from portal_plugins.bigquery.model import (
    BigQueryTechnicalAssetConfiguration as BigQueryTechnicalAssetConfigurationModel,
)
from portal_plugins.bigquery.settings import settings


ENVIRONMENT = "{environment}"
INVALID_CHARACTERS = re.compile(r"[^A-Za-z0-9_]+")


class DatasetNaming(str, Enum):
    ASSET = "asset"
    DATA_PRODUCT = "data_product"
    OWN = "own"


class BigQueryTechnicalAssetConfiguration(TechnicalAssetPlugin):
    name: ClassVar[str] = NAME
    version: ClassVar[str] = "1.0"

    dataset_naming: str = "asset"
    dataset_id: str = ""

    _platform_metadata = PlatformMetadata(
        result_string_template="{dataset_id}",
        technical_info_template="{project_id}.{dataset_id}",
        display_name="BigQuery",
        icon_name="bigquery-logo.svg",
        icon_package="portal_plugins.bigquery",
        platform_key="bigquery",
        parent_platform="gcp",
        result_label="Resulting dataset",
        result_tooltip="The dataset you can access through this technical asset",
        detailed_name="Dataset",
    )

    class Meta:
        orm_model = BigQueryTechnicalAssetConfigurationModel

    get_url = classmethod(get_gcp_plugin_url)

    @field_validator("dataset_naming")
    @classmethod
    def validate_dataset_naming(cls, dataset_naming: str) -> str:
        return DatasetNaming(dataset_naming).value

    @field_validator("dataset_id")
    @classmethod
    def validate_dataset_id(cls, dataset_id: str) -> str:
        if INVALID_CHARACTERS.search(dataset_id.replace(ENVIRONMENT, "")):
            raise ValueError(
                "A BigQuery dataset can only contain letters, numbers and underscores, "
                f"and {ENVIRONMENT} for the name of the environment"
            )
        return dataset_id

    def validate_configuration(self, context: PluginContext, db: Session) -> None:
        self.dataset_id = self._dataset_id(context)
        if not self.dataset_id:
            raise ValueError("Fill in the dataset")
        generated = self.dataset_naming != DatasetNaming.OWN
        if generated and not (
            self._slug(context.data_product.namespace)
            and self._slug(context.technical_asset.namespace)
        ):
            raise ValueError(
                "The namespaces hold no letters or numbers to name the dataset after, "
                "choose your own name"
            )
        self._ensure_unused(context, db, allow_same_data_product=not generated)

    def validate_custom_configuration(
        self, context: PluginContext, db: Session
    ) -> None:
        self.validate_configuration(context, db)

    def get_configuration(
        self, configs: list[BigQueryConfig]
    ) -> Optional[BigQueryConfig]:
        return next(iter(configs), None)

    def render_template(
        self,
        template,
        *,
        plugin_context,
        environment=None,
        platform_config=None,
        **context,
    ) -> str:
        is_stored = plugin_context.technical_asset.id is not None
        dataset_id = self.dataset_id if is_stored else self._dataset_id(plugin_context)
        if environment:
            dataset_id = self._in_environment(dataset_id, environment)
        context = {
            **context,
            "project_id": (platform_config or {}).get("project_id", ""),
            "dataset_id": dataset_id,
        }
        return (
            super()
            .render_template(template, plugin_context=plugin_context, **context)
            .lstrip(".")
        )

    @classmethod
    def get_ui_metadata(cls, db: Session) -> list[UIElementMetadata]:
        options = [
            SelectOption(
                label="Data Product and Technical Asset", value=DatasetNaming.ASSET
            ),
            SelectOption(label="Own name", value=DatasetNaming.OWN),
        ]
        if settings.BIGQUERY_DATA_PRODUCT_DATASET_FORMAT:
            options.insert(
                1,
                SelectOption(
                    label="Data Product only", value=DatasetNaming.DATA_PRODUCT
                ),
            )
        base_metadata = super().get_ui_metadata(db)
        base_metadata += [
            UIElementMetadata(
                name="dataset_naming",
                label="Dataset name",
                type=UIElementType.Radio,
                tooltip="What the dataset is named after",
                required=True,
                radio=UIElementRadio(
                    initial_value=DatasetNaming.ASSET, options=options
                ),
            ),
            UIElementMetadata(
                name="dataset_id",
                label="Dataset",
                type=UIElementType.String,
                tooltip=f"Use {ENVIRONMENT} where the name of the environment goes, for example sales_{ENVIRONMENT}",
                required=True,
                string=UIElementString(initial_value=""),
                depends_on=[
                    FieldDependency(
                        field_name="dataset_naming", value=DatasetNaming.OWN
                    )
                ],
            ),
        ]
        return base_metadata

    def _dataset_id(self, context: PluginContext) -> str:
        if self.dataset_naming == DatasetNaming.OWN:
            return self.dataset_id
        dataset_format = settings.BIGQUERY_DATASET_FORMAT
        if self.dataset_naming == DatasetNaming.DATA_PRODUCT:
            dataset_format = settings.BIGQUERY_DATA_PRODUCT_DATASET_FORMAT
            if not dataset_format:
                raise ValueError(
                    "Naming a dataset after only the Data Product is not enabled"
                )
        return dataset_format.format(
            data_product=self._slug(context.data_product.namespace),
            asset=self._slug(context.technical_asset.namespace),
            environment=ENVIRONMENT,
        )

    def _ensure_unused(
        self, context: PluginContext, db: Session, *, allow_same_data_product: bool
    ) -> None:
        db.execute(select(func.pg_advisory_xact_lock(func.hashtext(NAME))))
        environments = db.scalars(select(Environment.acronym)).all()
        names = self._in_environments(self.dataset_id, environments)
        others = db.execute(
            select(
                TechnicalAsset.owner_id,
                BigQueryTechnicalAssetConfigurationModel.dataset_id,
            ).join(
                BigQueryTechnicalAssetConfigurationModel,
                BigQueryTechnicalAssetConfigurationModel.id
                == TechnicalAsset.configuration_id,
            ),
            execution_options=UNFILTERED,
        )
        for owner_id, dataset_id in others:
            if allow_same_data_product and owner_id == context.data_product.id:
                continue
            used = names & self._in_environments(dataset_id, environments)
            if used:
                name = self.dataset_id if self.dataset_id in used else min(used)
                raise ValueError(
                    f"The dataset '{name}' is already used by another "
                    "Technical Asset, choose a different name"
                )

    @classmethod
    def _in_environments(cls, dataset_id: str, environments: Sequence[str]) -> set[str]:
        return {
            dataset_id,
            *(cls._in_environment(dataset_id, name) for name in environments),
        }

    @classmethod
    def _in_environment(cls, dataset_id: str, environment: str) -> str:
        return dataset_id.replace(ENVIRONMENT, cls._slug(environment))

    @staticmethod
    def _slug(name: str) -> str:
        return INVALID_CHARACTERS.sub("_", name).strip("_").lower()
