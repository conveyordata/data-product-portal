import re
from typing import ClassVar, Optional

from pydantic import field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.configuration.environments.platform_service_configurations.schemas import (
    BigQueryConfig,
)
from app.core.gcp.get_url import get_gcp_plugin_url
from app.data_products.technical_assets.enums import TechnicalMapping
from app.data_products.technical_assets.model import TechnicalAsset
from app.database.database import UNFILTERED
from app.technical_asset_configuration.base_schema import (
    PlatformMetadata,
    PluginContext,
    TechnicalAssetPlugin,
    UIElementMetadata,
    UIElementString,
)
from app.technical_asset_configuration.enums import UIElementType
from portal_plugins.bigquery.model import (
    NAME,
)
from portal_plugins.bigquery.model import (
    BigQueryTechnicalAssetConfiguration as BigQueryTechnicalAssetConfigurationModel,
)

INVALID_CHARACTERS = re.compile(r"[^A-Za-z0-9_]")


class BigQueryTechnicalAssetConfiguration(TechnicalAssetPlugin):
    name: ClassVar[str] = NAME
    version: ClassVar[str] = "1.0"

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

    @field_validator("dataset_id")
    @classmethod
    def validate_dataset_id(cls, dataset_id: str) -> str:
        if INVALID_CHARACTERS.search(dataset_id):
            raise ValueError(
                "A BigQuery dataset can only contain letters, numbers and underscores"
            )
        return dataset_id

    def validate_configuration(self, context: PluginContext, db: Session) -> None:
        generated = not self.dataset_id
        self.dataset_id = self._dataset_id_or_default(context)
        prefix = f"{self._sanitize(context.data_product.namespace)}__"
        if not self.dataset_id.startswith(prefix):
            raise ValueError(f"The dataset must start with '{prefix}'")
        self._ensure_unused(context, db, allow_same_data_product=not generated)

    def validate_custom_configuration(
        self, context: PluginContext, db: Session
    ) -> None:
        if not self.dataset_id:
            raise ValueError("Fill in the dataset when the technical mapping is custom")
        self._ensure_unused(context, db, allow_same_data_product=True)

    def get_configuration(
        self, configs: list[BigQueryConfig]
    ) -> Optional[BigQueryConfig]:
        return next(iter(configs), None)

    def render_template(
        self, template, *, plugin_context, platform_config=None, **context
    ) -> str:
        context = {
            **context,
            "project_id": (platform_config or {}).get("project_id", ""),
            "dataset_id": self._dataset_id_or_default(plugin_context),
        }
        return (
            super()
            .render_template(template, plugin_context=plugin_context, **context)
            .lstrip(".")
        )

    @classmethod
    def get_ui_metadata(cls, db: Session) -> list[UIElementMetadata]:
        base_metadata = super().get_ui_metadata(db)
        base_metadata += [
            UIElementMetadata(
                name="dataset_id",
                label="Dataset",
                type=UIElementType.String,
                tooltip="Leave empty to name the dataset after the Data Product and the Technical Asset. Required when the technical mapping is custom",
                required=False,
                string=UIElementString(initial_value=""),
            ),
        ]
        return base_metadata

    def _dataset_id_or_default(self, context: PluginContext) -> str:
        if context.technical_asset.technical_mapping == TechnicalMapping.Custom:
            return self.dataset_id
        return self.dataset_id or self._sanitize(
            f"{context.data_product.namespace}__{context.technical_asset.namespace}"
        )

    def _ensure_unused(
        self, context: PluginContext, db: Session, *, allow_same_data_product: bool
    ) -> None:
        db.execute(select(func.pg_advisory_xact_lock(func.hashtext(self.dataset_id))))
        owners = db.scalars(
            select(TechnicalAsset.owner_id)
            .join(
                BigQueryTechnicalAssetConfigurationModel,
                BigQueryTechnicalAssetConfigurationModel.id
                == TechnicalAsset.configuration_id,
            )
            .where(
                BigQueryTechnicalAssetConfigurationModel.dataset_id == self.dataset_id
            ),
            execution_options=UNFILTERED,
        ).all()
        if any(
            owner != context.data_product.id or not allow_same_data_product
            for owner in owners
        ):
            raise ValueError(
                f"The dataset '{self.dataset_id}' is already used by another "
                "Technical Asset, fill in a different one in the Dataset field"
            )

    @staticmethod
    def _sanitize(name: str) -> str:
        return INVALID_CHARACTERS.sub("_", name).lstrip("_")
