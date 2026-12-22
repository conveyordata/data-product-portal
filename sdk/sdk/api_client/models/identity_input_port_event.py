from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.identity_input_port_event_consuming_identity_type import (
    IdentityInputPortEventConsumingIdentityType,
)

T = TypeVar("T", bound="IdentityInputPortEvent")


@_attrs_define
class IdentityInputPortEvent:
    """
    Attributes:
        id (UUID):
        consuming_identity_id (UUID):
        consuming_identity_type (IdentityInputPortEventConsumingIdentityType):
        output_port_id (UUID):
        producing_data_product_id (UUID):
    """

    id: UUID
    consuming_identity_id: UUID
    consuming_identity_type: IdentityInputPortEventConsumingIdentityType
    output_port_id: UUID
    producing_data_product_id: UUID
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        consuming_identity_id = str(self.consuming_identity_id)

        consuming_identity_type = self.consuming_identity_type.value

        output_port_id = str(self.output_port_id)

        producing_data_product_id = str(self.producing_data_product_id)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "consuming_identity_id": consuming_identity_id,
                "consuming_identity_type": consuming_identity_type,
                "output_port_id": output_port_id,
                "producing_data_product_id": producing_data_product_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = UUID(d.pop("id"))

        consuming_identity_id = UUID(d.pop("consuming_identity_id"))

        consuming_identity_type = IdentityInputPortEventConsumingIdentityType(
            d.pop("consuming_identity_type")
        )

        output_port_id = UUID(d.pop("output_port_id"))

        producing_data_product_id = UUID(d.pop("producing_data_product_id"))

        identity_input_port_event = cls(
            id=id,
            consuming_identity_id=consuming_identity_id,
            consuming_identity_type=consuming_identity_type,
            output_port_id=output_port_id,
            producing_data_product_id=producing_data_product_id,
        )

        identity_input_port_event.additional_properties = d
        return identity_input_port_event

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
