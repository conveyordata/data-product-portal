from typing import Any, Optional, Sequence
from uuid import UUID

from pydantic import AliasPath, Field, computed_field

from app.configuration.access_modes.schema_response import AccessMode
from app.configuration.domains.schema import Domain
from app.configuration.environments.platform_service_configurations.schema_response import (
    EnvironmentConfigsGetItem,
)
from app.configuration.platforms.platform_services.schema import PlatformService
from app.configuration.tags.schema import Tag
from app.data_products.output_port_technical_assets_link.schema import (
    TechnicalAssetOutputPortAssociation,
)
from app.data_products.output_ports.schema import OutputPort
from app.data_products.schema import DataProduct
from app.data_products.schema_response import DataProductEnvironment
from app.data_products.technical_assets.enums import TechnicalMapping
from app.data_products.technical_assets.status import TechnicalAssetStatus
from app.shared.schema import ORMModel
from app.technical_asset_configuration.base_schema import (
    ConfigurationFieldError,
    EnvironmentFieldError,
    PluginContext,
    TechnicalAssetContext,
)
from app.technical_asset_configuration.schema_union import DataOutputConfiguration


class InvalidConfigurationResponse(ORMModel):
    detail: str | list[ConfigurationFieldError]


INVALID_CONFIGURATION_RESPONSE = {
    "model": InvalidConfigurationResponse,
    "description": "Invalid configuration",
    "content": {
        "application/json": {
            "example": {
                "detail": [
                    {
                        "environment_id": "random environment id",
                        "field": "size",
                        "message": "Option is not allowed in this environment",
                    }
                ]
            }
        }
    },
}


class InvalidEnvironmentConfigurationResponse(ORMModel):
    detail: str | list[EnvironmentFieldError]


INVALID_ENVIRONMENT_CONFIGURATION_RESPONSE = {
    "model": InvalidEnvironmentConfigurationResponse,
    "description": "Invalid environment configuration",
    "content": {
        "application/json": {
            "example": {
                "detail": [
                    {
                        "environment_id": "random environment id",
                        "field": "size",
                        "message": "Option is not allowed in this environment",
                    }
                ]
            }
        }
    },
}


class TechnicalInfo(ORMModel):
    environment_id: UUID
    environment: str
    info: Optional[str]


def compute_technical_info(
    configuration: DataOutputConfiguration,
    service: PlatformService,
    environment_configurations: list[EnvironmentConfigsGetItem],
    plugin_context: PluginContext,
) -> list[TechnicalInfo]:
    result = []
    for env_config in environment_configurations:
        plugin_config = configuration.get_configuration(env_config.config)
        context = plugin_config.model_dump() if plugin_config else {}
        context["environment"] = env_config.environment.acronym
        info = configuration.render_template(
            service.technical_info_template, plugin_context=plugin_context, **context
        )
        result.append(
            TechnicalInfo(
                environment_id=env_config.environment.id,
                environment=env_config.environment.name,
                info=info,
            )
        )
    return result


class OutputPortLink(TechnicalAssetOutputPortAssociation):
    output_port: OutputPort


class GetTechnicalAssetsResponseItem(ORMModel):
    id: UUID
    name: str
    description: str
    namespace: str
    owner_id: UUID
    platform_id: Optional[UUID] = None
    service_id: Optional[UUID] = None
    status: TechnicalAssetStatus
    technical_mapping: TechnicalMapping
    access_modes: list[AccessMode]

    configuration: DataOutputConfiguration
    owner: DataProduct
    environments: list[DataProductEnvironment] = Field(
        validation_alias=AliasPath("owner", "environments")
    )

    service: Optional[PlatformService] = Field(default=None, exclude=True)
    environment_configurations: list[EnvironmentConfigsGetItem] = Field(exclude=True)
    domain: Domain = Field(validation_alias=AliasPath("owner", "domain"), exclude=True)

    def plugin_context(self) -> PluginContext:
        return PluginContext(
            technical_asset=TechnicalAssetContext.model_validate(self),
            data_product=self.owner,
            domain=self.domain,
        )

    @computed_field(
        description="DEPRECATED: Use 'technical_mapping' instead. "
        "This field will be removed in a future version."
    )
    def sourceAligned(self) -> bool:
        """Backwards compatibility: convert technical_mapping back to source_aligned."""
        return self.technical_mapping == TechnicalMapping.Custom

    @computed_field
    def result_string(self) -> str:
        if self.service is None:
            return ""
        return self.configuration.render_template(
            self.service.result_string_template,
            plugin_context=self.plugin_context(),
        )

    @computed_field
    def technical_info(self) -> list[TechnicalInfo]:
        if self.service is None:
            # Technical info is per environment platform configuration, and there
            # is no platform here to have one.
            return []
        return compute_technical_info(
            self.configuration,
            self.service,
            self.environment_configurations,
            self.plugin_context(),
        )

    output_port_links: list[OutputPortLink]
    tags: list[Tag]


class GetTechnicalAssetResponse(GetTechnicalAssetsResponseItem):
    environment_values: dict[UUID, dict[str, Any]]


class GetTechnicalAssetsResponse(ORMModel):
    technical_assets: Sequence[GetTechnicalAssetsResponseItem]


class UpdateTechnicalAssetResponse(ORMModel):
    id: UUID


class CreateTechnicalAssetResponse(ORMModel):
    id: UUID
