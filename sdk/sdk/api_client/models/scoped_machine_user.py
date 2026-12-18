from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ScopedMachineUser")


@_attrs_define
class ScopedMachineUser:
    """
    Attributes:
        id (UUID):
        external_id (str):
        display_name (str):
        data_product_id (UUID):
        has_token (bool):
    """

    id: UUID
    external_id: str
    display_name: str
    data_product_id: UUID
    has_token: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        external_id = self.external_id

        display_name = self.display_name

        data_product_id = str(self.data_product_id)

        has_token = self.has_token

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "external_id": external_id,
                "display_name": display_name,
                "data_product_id": data_product_id,
                "has_token": has_token,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = UUID(d.pop("id"))

        external_id = d.pop("external_id")

        display_name = d.pop("display_name")

        data_product_id = UUID(d.pop("data_product_id"))

        has_token = d.pop("has_token")

        scoped_machine_user = cls(
            id=id,
            external_id=external_id,
            display_name=display_name,
            data_product_id=data_product_id,
            has_token=has_token,
        )

        scoped_machine_user.additional_properties = d
        return scoped_machine_user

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
