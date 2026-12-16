from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.technical_asset_configuration_update_configuration_type_0 import (
        TechnicalAssetConfigurationUpdateConfigurationType0,
    )
    from ..models.technical_asset_configuration_update_environment_values_type_0 import (
        TechnicalAssetConfigurationUpdateEnvironmentValuesType0,
    )


T = TypeVar("T", bound="TechnicalAssetConfigurationUpdate")


@_attrs_define
class TechnicalAssetConfigurationUpdate:
    """
    Attributes:
        configuration (None | TechnicalAssetConfigurationUpdateConfigurationType0 | Unset):
        environment_values (None | TechnicalAssetConfigurationUpdateEnvironmentValuesType0 | Unset):
    """

    configuration: (
        None | TechnicalAssetConfigurationUpdateConfigurationType0 | Unset
    ) = UNSET
    environment_values: (
        None | TechnicalAssetConfigurationUpdateEnvironmentValuesType0 | Unset
    ) = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.technical_asset_configuration_update_configuration_type_0 import (
            TechnicalAssetConfigurationUpdateConfigurationType0,  # noqa: PLC0415
        )
        from ..models.technical_asset_configuration_update_environment_values_type_0 import (
            TechnicalAssetConfigurationUpdateEnvironmentValuesType0,  # noqa: PLC0415
        )

        configuration: dict[str, Any] | None | Unset
        if isinstance(self.configuration, Unset):
            configuration = UNSET
        elif isinstance(
            self.configuration, TechnicalAssetConfigurationUpdateConfigurationType0
        ):
            configuration = self.configuration.to_dict()
        else:
            configuration = self.configuration

        environment_values: dict[str, Any] | None | Unset
        if isinstance(self.environment_values, Unset):
            environment_values = UNSET
        elif isinstance(
            self.environment_values,
            TechnicalAssetConfigurationUpdateEnvironmentValuesType0,
        ):
            environment_values = self.environment_values.to_dict()
        else:
            environment_values = self.environment_values

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if configuration is not UNSET:
            field_dict["configuration"] = configuration
        if environment_values is not UNSET:
            field_dict["environment_values"] = environment_values

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.technical_asset_configuration_update_configuration_type_0 import (
            TechnicalAssetConfigurationUpdateConfigurationType0,  # noqa: PLC0415
        )
        from ..models.technical_asset_configuration_update_environment_values_type_0 import (
            TechnicalAssetConfigurationUpdateEnvironmentValuesType0,  # noqa: PLC0415
        )

        d = dict(src_dict)

        def _parse_configuration(
            data: object,
        ) -> None | TechnicalAssetConfigurationUpdateConfigurationType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                configuration_type_0 = (
                    TechnicalAssetConfigurationUpdateConfigurationType0.from_dict(data)
                )

                return configuration_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                None | TechnicalAssetConfigurationUpdateConfigurationType0 | Unset, data
            )

        configuration = _parse_configuration(d.pop("configuration", UNSET))

        def _parse_environment_values(
            data: object,
        ) -> None | TechnicalAssetConfigurationUpdateEnvironmentValuesType0 | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                environment_values_type_0 = (
                    TechnicalAssetConfigurationUpdateEnvironmentValuesType0.from_dict(
                        data
                    )
                )

                return environment_values_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                None | TechnicalAssetConfigurationUpdateEnvironmentValuesType0 | Unset,
                data,
            )

        environment_values = _parse_environment_values(
            d.pop("environment_values", UNSET)
        )

        technical_asset_configuration_update = cls(
            configuration=configuration,
            environment_values=environment_values,
        )

        technical_asset_configuration_update.additional_properties = d
        return technical_asset_configuration_update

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
