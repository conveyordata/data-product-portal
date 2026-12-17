from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.technical_asset_sharing import TechnicalAssetSharing

T = TypeVar("T", bound="TechnicalAssetTypeSharing")


@_attrs_define
class TechnicalAssetTypeSharing:
    """
    Attributes:
        technical_asset_type (str):
        shareable_with (TechnicalAssetSharing):
    """

    technical_asset_type: str
    shareable_with: TechnicalAssetSharing
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        technical_asset_type = self.technical_asset_type

        shareable_with = self.shareable_with.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "technical_asset_type": technical_asset_type,
                "shareable_with": shareable_with,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        technical_asset_type = d.pop("technical_asset_type")

        shareable_with = TechnicalAssetSharing(d.pop("shareable_with"))

        technical_asset_type_sharing = cls(
            technical_asset_type=technical_asset_type,
            shareable_with=shareable_with,
        )

        technical_asset_type_sharing.additional_properties = d
        return technical_asset_type_sharing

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
