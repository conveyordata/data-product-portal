from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.allowed_consumers import AllowedConsumers

T = TypeVar("T", bound="TechnicalAssetTypeAllowedConsumers")


@_attrs_define
class TechnicalAssetTypeAllowedConsumers:
    """
    Attributes:
        technical_asset_type (str):
        allowed_consumers (AllowedConsumers):
    """

    technical_asset_type: str
    allowed_consumers: AllowedConsumers
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        technical_asset_type = self.technical_asset_type

        allowed_consumers = self.allowed_consumers.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "technical_asset_type": technical_asset_type,
                "allowed_consumers": allowed_consumers,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        technical_asset_type = d.pop("technical_asset_type")

        allowed_consumers = AllowedConsumers(d.pop("allowed_consumers"))

        technical_asset_type_allowed_consumers = cls(
            technical_asset_type=technical_asset_type,
            allowed_consumers=allowed_consumers,
        )

        technical_asset_type_allowed_consumers.additional_properties = d
        return technical_asset_type_allowed_consumers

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
