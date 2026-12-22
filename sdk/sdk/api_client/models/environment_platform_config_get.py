from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.aws_environment_platform_configuration import (
        AWSEnvironmentPlatformConfiguration,
    )
    from ..models.azure_environment_platform_configuration import (
        AzureEnvironmentPlatformConfiguration,
    )
    from ..models.databricks_environment_platform_configuration import (
        DatabricksEnvironmentPlatformConfiguration,
    )
    from ..models.environment import Environment
    from ..models.gcp_environment_platform_configuration import (
        GCPEnvironmentPlatformConfiguration,
    )
    from ..models.platform import Platform


T = TypeVar("T", bound="EnvironmentPlatformConfigGet")


@_attrs_define
class EnvironmentPlatformConfigGet:
    """
    Attributes:
        config (AWSEnvironmentPlatformConfiguration | AzureEnvironmentPlatformConfiguration |
            DatabricksEnvironmentPlatformConfiguration | GCPEnvironmentPlatformConfiguration):
        id (UUID):
        environment (Environment):
        platform (Platform):
    """

    config: (
        AWSEnvironmentPlatformConfiguration
        | AzureEnvironmentPlatformConfiguration
        | DatabricksEnvironmentPlatformConfiguration
        | GCPEnvironmentPlatformConfiguration
    )
    id: UUID
    environment: Environment
    platform: Platform
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.aws_environment_platform_configuration import (
            AWSEnvironmentPlatformConfiguration,  # noqa: PLC0415
        )
        from ..models.azure_environment_platform_configuration import (
            AzureEnvironmentPlatformConfiguration,  # noqa: PLC0415
        )
        from ..models.databricks_environment_platform_configuration import (
            DatabricksEnvironmentPlatformConfiguration,  # noqa: PLC0415
        )

        config: dict[str, Any]
        if isinstance(self.config, AWSEnvironmentPlatformConfiguration):
            config = self.config.to_dict()
        elif isinstance(self.config, DatabricksEnvironmentPlatformConfiguration):
            config = self.config.to_dict()
        elif isinstance(self.config, AzureEnvironmentPlatformConfiguration):
            config = self.config.to_dict()
        else:
            config = self.config.to_dict()

        id = str(self.id)

        environment = self.environment.to_dict()

        platform = self.platform.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "config": config,
                "id": id,
                "environment": environment,
                "platform": platform,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.aws_environment_platform_configuration import (
            AWSEnvironmentPlatformConfiguration,  # noqa: PLC0415
        )
        from ..models.azure_environment_platform_configuration import (
            AzureEnvironmentPlatformConfiguration,  # noqa: PLC0415
        )
        from ..models.databricks_environment_platform_configuration import (
            DatabricksEnvironmentPlatformConfiguration,  # noqa: PLC0415
        )
        from ..models.environment import Environment  # noqa: PLC0415
        from ..models.gcp_environment_platform_configuration import (
            GCPEnvironmentPlatformConfiguration,  # noqa: PLC0415
        )
        from ..models.platform import Platform  # noqa: PLC0415

        d = dict(src_dict)

        def _parse_config(
            data: object,
        ) -> (
            AWSEnvironmentPlatformConfiguration
            | AzureEnvironmentPlatformConfiguration
            | DatabricksEnvironmentPlatformConfiguration
            | GCPEnvironmentPlatformConfiguration
        ):
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                config_type_0 = AWSEnvironmentPlatformConfiguration.from_dict(data)

                return config_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                config_type_1 = DatabricksEnvironmentPlatformConfiguration.from_dict(
                    data
                )

                return config_type_1
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                config_type_2 = AzureEnvironmentPlatformConfiguration.from_dict(data)

                return config_type_2
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            if not isinstance(data, dict):
                raise TypeError()
            config_type_3 = GCPEnvironmentPlatformConfiguration.from_dict(data)

            return config_type_3

        config = _parse_config(d.pop("config"))

        id = UUID(d.pop("id"))

        environment = Environment.from_dict(d.pop("environment"))

        platform = Platform.from_dict(d.pop("platform"))

        environment_platform_config_get = cls(
            config=config,
            id=id,
            environment=environment,
            platform=platform,
        )

        environment_platform_config_get.additional_properties = d
        return environment_platform_config_get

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
