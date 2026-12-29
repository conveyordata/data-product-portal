from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.aws_glue_config import AWSGlueConfig
    from ..models.awss3_config import AWSS3Config
    from ..models.azure_blob_config import AzureBlobConfig
    from ..models.big_query_config import BigQueryConfig
    from ..models.databricks_config import DatabricksConfig
    from ..models.environment import Environment
    from ..models.platform import Platform
    from ..models.platform_service import PlatformService
    from ..models.postgre_sql_config import PostgreSQLConfig
    from ..models.redshift_config import RedshiftConfig
    from ..models.snowflake_config import SnowflakeConfig


T = TypeVar("T", bound="EnvironmentConfigsGetItem")


@_attrs_define
class EnvironmentConfigsGetItem:
    """
    Attributes:
        config (list[AWSGlueConfig | AWSS3Config | AzureBlobConfig | BigQueryConfig | DatabricksConfig |
            PostgreSQLConfig | RedshiftConfig | SnowflakeConfig]):
        id (UUID):
        platform (Platform):
        environment (Environment):
        service (PlatformService):
    """

    config: list[
        AWSGlueConfig
        | AWSS3Config
        | AzureBlobConfig
        | BigQueryConfig
        | DatabricksConfig
        | PostgreSQLConfig
        | RedshiftConfig
        | SnowflakeConfig
    ]
    id: UUID
    platform: Platform
    environment: Environment
    service: PlatformService
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.aws_glue_config import AWSGlueConfig  # noqa: PLC0415
        from ..models.awss3_config import AWSS3Config  # noqa: PLC0415
        from ..models.azure_blob_config import AzureBlobConfig  # noqa: PLC0415
        from ..models.big_query_config import BigQueryConfig  # noqa: PLC0415
        from ..models.postgre_sql_config import PostgreSQLConfig  # noqa: PLC0415
        from ..models.redshift_config import RedshiftConfig  # noqa: PLC0415
        from ..models.snowflake_config import SnowflakeConfig  # noqa: PLC0415

        config = []
        for config_item_data in self.config:
            config_item: dict[str, Any]
            if isinstance(config_item_data, AWSS3Config):
                config_item = config_item_data.to_dict()
            elif isinstance(config_item_data, AWSGlueConfig):
                config_item = config_item_data.to_dict()
            elif isinstance(config_item_data, SnowflakeConfig):
                config_item = config_item_data.to_dict()
            elif isinstance(config_item_data, RedshiftConfig):
                config_item = config_item_data.to_dict()
            elif isinstance(config_item_data, PostgreSQLConfig):
                config_item = config_item_data.to_dict()
            elif isinstance(config_item_data, AzureBlobConfig):
                config_item = config_item_data.to_dict()
            elif isinstance(config_item_data, BigQueryConfig):
                config_item = config_item_data.to_dict()
            else:
                config_item = config_item_data.to_dict()

            config.append(config_item)

        id = str(self.id)

        platform = self.platform.to_dict()

        environment = self.environment.to_dict()

        service = self.service.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "config": config,
                "id": id,
                "platform": platform,
                "environment": environment,
                "service": service,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.aws_glue_config import AWSGlueConfig  # noqa: PLC0415
        from ..models.awss3_config import AWSS3Config  # noqa: PLC0415
        from ..models.azure_blob_config import AzureBlobConfig  # noqa: PLC0415
        from ..models.big_query_config import BigQueryConfig  # noqa: PLC0415
        from ..models.databricks_config import DatabricksConfig  # noqa: PLC0415
        from ..models.environment import Environment  # noqa: PLC0415
        from ..models.platform import Platform  # noqa: PLC0415
        from ..models.platform_service import PlatformService  # noqa: PLC0415
        from ..models.postgre_sql_config import PostgreSQLConfig  # noqa: PLC0415
        from ..models.redshift_config import RedshiftConfig  # noqa: PLC0415
        from ..models.snowflake_config import SnowflakeConfig  # noqa: PLC0415

        d = dict(src_dict)
        config = []
        _config = d.pop("config")
        for config_item_data in _config:

            def _parse_config_item(
                data: object,
            ) -> (
                AWSGlueConfig
                | AWSS3Config
                | AzureBlobConfig
                | BigQueryConfig
                | DatabricksConfig
                | PostgreSQLConfig
                | RedshiftConfig
                | SnowflakeConfig
            ):
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    config_item_type_0 = AWSS3Config.from_dict(data)

                    return config_item_type_0
                except (TypeError, ValueError, AttributeError, KeyError):
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    config_item_type_1 = AWSGlueConfig.from_dict(data)

                    return config_item_type_1
                except (TypeError, ValueError, AttributeError, KeyError):
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    config_item_type_2 = SnowflakeConfig.from_dict(data)

                    return config_item_type_2
                except (TypeError, ValueError, AttributeError, KeyError):
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    config_item_type_3 = RedshiftConfig.from_dict(data)

                    return config_item_type_3
                except (TypeError, ValueError, AttributeError, KeyError):
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    config_item_type_4 = PostgreSQLConfig.from_dict(data)

                    return config_item_type_4
                except (TypeError, ValueError, AttributeError, KeyError):
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    config_item_type_5 = AzureBlobConfig.from_dict(data)

                    return config_item_type_5
                except (TypeError, ValueError, AttributeError, KeyError):
                    pass
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    config_item_type_6 = BigQueryConfig.from_dict(data)

                    return config_item_type_6
                except (TypeError, ValueError, AttributeError, KeyError):
                    pass
                if not isinstance(data, dict):
                    raise TypeError()
                config_item_type_7 = DatabricksConfig.from_dict(data)

                return config_item_type_7

            config_item = _parse_config_item(config_item_data)

            config.append(config_item)

        id = UUID(d.pop("id"))

        platform = Platform.from_dict(d.pop("platform"))

        environment = Environment.from_dict(d.pop("environment"))

        service = PlatformService.from_dict(d.pop("service"))

        environment_configs_get_item = cls(
            config=config,
            id=id,
            platform=platform,
            environment=environment,
            service=service,
        )

        environment_configs_get_item.additional_properties = d
        return environment_configs_get_item

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
