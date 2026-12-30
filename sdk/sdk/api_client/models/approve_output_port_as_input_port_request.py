from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="ApproveOutputPortAsInputPortRequest")


@_attrs_define
class ApproveOutputPortAsInputPortRequest:
    """
    Attributes:
        consuming_data_product_id (None | Unset | UUID):
        consuming_identity_id (None | Unset | UUID):
        decision_note (None | str | Unset):
    """

    consuming_data_product_id: None | Unset | UUID = UNSET
    consuming_identity_id: None | Unset | UUID = UNSET
    decision_note: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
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

        decision_note: None | str | Unset
        if isinstance(self.decision_note, Unset):
            decision_note = UNSET
        else:
            decision_note = self.decision_note

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if consuming_data_product_id is not UNSET:
            field_dict["consuming_data_product_id"] = consuming_data_product_id
        if consuming_identity_id is not UNSET:
            field_dict["consuming_identity_id"] = consuming_identity_id
        if decision_note is not UNSET:
            field_dict["decision_note"] = decision_note

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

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

        def _parse_decision_note(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        decision_note = _parse_decision_note(d.pop("decision_note", UNSET))

        approve_output_port_as_input_port_request = cls(
            consuming_data_product_id=consuming_data_product_id,
            consuming_identity_id=consuming_identity_id,
            decision_note=decision_note,
        )

        approve_output_port_as_input_port_request.additional_properties = d
        return approve_output_port_as_input_port_request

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
