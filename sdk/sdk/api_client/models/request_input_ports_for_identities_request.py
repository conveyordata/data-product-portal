from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.request_input_ports_for_abstract_data_product_request_item import (
        RequestInputPortsForAbstractDataProductRequestItem,
    )


T = TypeVar("T", bound="RequestInputPortsForIdentitiesRequest")


@_attrs_define
class RequestInputPortsForIdentitiesRequest:
    """
    Attributes:
        consuming_identity_ids (list[UUID]):
        output_ports (list[RequestInputPortsForAbstractDataProductRequestItem]):
        justification (str):
    """

    consuming_identity_ids: list[UUID]
    output_ports: list[RequestInputPortsForAbstractDataProductRequestItem]
    justification: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        consuming_identity_ids = []
        for consuming_identity_ids_item_data in self.consuming_identity_ids:
            consuming_identity_ids_item = str(consuming_identity_ids_item_data)
            consuming_identity_ids.append(consuming_identity_ids_item)

        output_ports = []
        for output_ports_item_data in self.output_ports:
            output_ports_item = output_ports_item_data.to_dict()
            output_ports.append(output_ports_item)

        justification = self.justification

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "consuming_identity_ids": consuming_identity_ids,
                "output_ports": output_ports,
                "justification": justification,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.request_input_ports_for_abstract_data_product_request_item import (
            RequestInputPortsForAbstractDataProductRequestItem,  # noqa: PLC0415
        )

        d = dict(src_dict)
        consuming_identity_ids = []
        _consuming_identity_ids = d.pop("consuming_identity_ids")
        for consuming_identity_ids_item_data in _consuming_identity_ids:
            consuming_identity_ids_item = UUID(consuming_identity_ids_item_data)

            consuming_identity_ids.append(consuming_identity_ids_item)

        output_ports = []
        _output_ports = d.pop("output_ports")
        for output_ports_item_data in _output_ports:
            output_ports_item = (
                RequestInputPortsForAbstractDataProductRequestItem.from_dict(
                    output_ports_item_data
                )
            )

            output_ports.append(output_ports_item)

        justification = d.pop("justification")

        request_input_ports_for_identities_request = cls(
            consuming_identity_ids=consuming_identity_ids,
            output_ports=output_ports,
            justification=justification,
        )

        request_input_ports_for_identities_request.additional_properties = d
        return request_input_ports_for_identities_request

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
