from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.identity_input_port import IdentityInputPort


T = TypeVar("T", bound="GetInputPortsForIdentityResponse")


@_attrs_define
class GetInputPortsForIdentityResponse:
    """
    Attributes:
        input_ports (list[IdentityInputPort]):
    """

    input_ports: list[IdentityInputPort]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        input_ports = []
        for input_ports_item_data in self.input_ports:
            input_ports_item = input_ports_item_data.to_dict()
            input_ports.append(input_ports_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "input_ports": input_ports,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.identity_input_port import IdentityInputPort  # noqa: PLC0415

        d = dict(src_dict)
        input_ports = []
        _input_ports = d.pop("input_ports")
        for input_ports_item_data in _input_ports:
            input_ports_item = IdentityInputPort.from_dict(input_ports_item_data)

            input_ports.append(input_ports_item)

        get_input_ports_for_identity_response = cls(
            input_ports=input_ports,
        )

        get_input_ports_for_identity_response.additional_properties = d
        return get_input_ports_for_identity_response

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
