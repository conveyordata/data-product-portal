from typing import Any, ClassVar

from app.technical_asset_configuration.base_model import BaseTechnicalAssetConfiguration
from app.technical_asset_configuration.base_schema import (
    PlatformMetadata,
    PluginContext,
    TechnicalAssetPlugin,
    UIElementMetadata,
    UIElementString,
)
from app.technical_asset_configuration.enums import UIElementType
from demo_plugins import GCPPlugin
from sqlalchemy.orm import Mapped, Session

NAME = "BigQueryTablePlugin"


class BigQueryTable(BaseTechnicalAssetConfiguration):
    __tablename__ = "bigquery_table_configurations"

    dataset: Mapped[str]
    table: Mapped[str]

    __mapper_args__ = {"polymorphic_identity": NAME}


class BigQueryTablePlugin(TechnicalAssetPlugin):
    name: ClassVar[str] = NAME
    version: ClassVar[str] = "1.0"

    dataset: str = ""
    table: str

    _platform_metadata = PlatformMetadata(
        display_name="BigQuery",
        icon_name="bigquery-logo.svg",
        icon_package="demo_plugins.bigquery",
        platform_key="bigquery",
        parent_platform="gcp",
        result_label="Resulting table",
        result_tooltip="The table you can access through this technical asset",
        result_string_template="{dataset}.{table}",
        technical_info_template="{dataset}.{table}",
        detailed_name="Table",
    )

    class Meta:
        orm_model = BigQueryTable

    get_url: ClassVar = GCPPlugin.get_url

    def validate_configuration(self, context: PluginContext, db: Session) -> None:
        self.dataset = context.data_product.namespace.replace("-", "_")

    def render_template(
        self, template: str, *, plugin_context: PluginContext, **context: Any
    ) -> str:
        dataset = plugin_context.data_product.namespace.replace("-", "_")
        return super().render_template(
            template, plugin_context=plugin_context, dataset=dataset, **context
        )

    def get_configuration(self, configs: list) -> None:
        return None

    @classmethod
    def get_ui_metadata(cls, db: Session) -> list[UIElementMetadata]:
        return super().get_ui_metadata(db) + [
            UIElementMetadata(
                name="table",
                label="Table",
                type=UIElementType.String,
                tooltip="The name of the table in BigQuery",
                required=True,
                string=UIElementString(initial_value=""),
            )
        ]
