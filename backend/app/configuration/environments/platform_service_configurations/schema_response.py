import json
from typing import Any, Sequence
from uuid import UUID

from pydantic import Field, field_validator

from app.configuration.environments.platform_service_configurations.schemas import (
    AWSGlueConfig,
    AWSS3Config,
    AzureBlobConfig,
    BigQueryConfig,
    DatabricksConfig,
)
from app.configuration.environments.platform_service_configurations.schemas.postgresql_schema import (
    PostgreSQLConfig,
)
from app.configuration.environments.platform_service_configurations.schemas.redshift_schema import (
    RedshiftConfig,
)
from app.configuration.environments.platform_service_configurations.schemas.snowflake_schema import (
    SnowflakeConfig,
)
from app.configuration.environments.schema_response import Environment
from app.configuration.platforms.platform_services.schema import PlatformService
from app.configuration.platforms.schema_response import Platform
from app.shared.schema import ORMModel

# The SDK takes the first type whose required fields are present, so DatabricksConfig,
# which only requires an identifier, comes last.
ConfigType = (
    AWSS3Config
    | AWSGlueConfig
    | SnowflakeConfig
    | RedshiftConfig
    | PostgreSQLConfig
    | AzureBlobConfig
    | BigQueryConfig
    | DatabricksConfig
)


class EnvironmentConfigsGetItem(ORMModel):
    config: list[ConfigType]
    id: UUID
    platform: Platform
    environment: Environment
    service: PlatformService
    platform_config: dict[str, Any] = Field(default={}, exclude=True)

    @field_validator("config", "platform_config", mode="before")
    @classmethod
    def parse_settings(cls, v: str | list | dict) -> list | dict:
        if isinstance(v, str):
            return json.loads(v)
        return v


class EnvironmentConfigsGet(ORMModel):
    environment_configs: Sequence[EnvironmentConfigsGetItem]
