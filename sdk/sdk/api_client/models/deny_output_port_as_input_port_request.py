from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="DenyOutputPortAsInputPortRequest")


@_attrs_define
class DenyOutputPortAsInputPortRequest:
    """
    Attributes:
        decision_note (str):
        consuming_data_product_id (None | Unset | UUID):
        consuming_identity_id (None | Unset | UUID):
    """

    decision_note: str
    consuming_data_product_id: None | Unset | UUID = UNSET
    consuming_identity_id: None | Unset | UUID = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        decision_note = self.decision_note

        consuming_data_product_id: None | str | Unset
        if isinstance(self.consuming_data_product_id, Unset):
            consuming_data_product_id = UNSET
        elif isinstance(self.consuming_data_product_id, UUID):
            consuming_data_product_id = str(self.consuming_data_product_id)
        else:
            consuming_data_product_id = self.consuming_data_product_id

        consuming_identity_id: None | str | Unset
        if isinstance(self.consuming_identity_id, Unset):
            consuming_identity_id = UNSET
        elif isinstance(self.consuming_identity_id, UUID):
            consuming_identity_id = str(self.consuming_identity_id)
        else:
            consuming_identity_id = self.consuming_identity_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "decision_note": decision_note,
            }
        )
        if consuming_data_product_id is not UNSET:
            field_dict["consuming_data_product_id"] = consuming_data_product_id
        if consuming_identity_id is not UNSET:
            field_dict["consuming_identity_id"] = consuming_identity_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        decision_note = d.pop("decision_note")

        def _parse_consuming_data_product_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                consuming_data_product_id_type_0 = UUID(data)

                return consuming_data_product_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        consuming_data_product_id = _parse_consuming_data_product_id(
            d.pop("consuming_data_product_id", UNSET)
        )

        def _parse_consuming_identity_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                consuming_identity_id_type_0 = UUID(data)

                return consuming_identity_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        consuming_identity_id = _parse_consuming_identity_id(
            d.pop("consuming_identity_id", UNSET)
        )

        deny_output_port_as_input_port_request = cls(
            decision_note=decision_note,
            consuming_data_product_id=consuming_data_product_id,
            consuming_identity_id=consuming_identity_id,
        )

        deny_output_port_as_input_port_request.additional_properties = d
        return deny_output_port_as_input_port_request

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
