from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.assistant_action_kind import AssistantActionKind
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.assistant_action_prefill import AssistantActionPrefill


T = TypeVar("T", bound="AssistantAction")


@_attrs_define
class AssistantAction:
    """
    Attributes:
        kind (AssistantActionKind):
        title (str):
        path (str):
        prefill (AssistantActionPrefill | Unset):
        output_port_id (None | Unset | UUID):
        data_product_id (None | Unset | UUID):
        request_id (None | Unset | UUID):
    """

    kind: AssistantActionKind
    title: str
    path: str
    prefill: AssistantActionPrefill | Unset = UNSET
    output_port_id: None | Unset | UUID = UNSET
    data_product_id: None | Unset | UUID = UNSET
    request_id: None | Unset | UUID = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind.value

        title = self.title

        path = self.path

        prefill: dict[str, Any] | Unset = UNSET
        if not isinstance(self.prefill, Unset):
            prefill = self.prefill.to_dict()

        output_port_id: None | str | Unset
        if isinstance(self.output_port_id, Unset):
            output_port_id = UNSET
        elif isinstance(self.output_port_id, UUID):
            output_port_id = str(self.output_port_id)
        else:
            output_port_id = self.output_port_id

        data_product_id: None | str | Unset
        if isinstance(self.data_product_id, Unset):
            data_product_id = UNSET
        elif isinstance(self.data_product_id, UUID):
            data_product_id = str(self.data_product_id)
        else:
            data_product_id = self.data_product_id

        request_id: None | str | Unset
        if isinstance(self.request_id, Unset):
            request_id = UNSET
        elif isinstance(self.request_id, UUID):
            request_id = str(self.request_id)
        else:
            request_id = self.request_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "kind": kind,
                "title": title,
                "path": path,
            }
        )
        if prefill is not UNSET:
            field_dict["prefill"] = prefill
        if output_port_id is not UNSET:
            field_dict["output_port_id"] = output_port_id
        if data_product_id is not UNSET:
            field_dict["data_product_id"] = data_product_id
        if request_id is not UNSET:
            field_dict["request_id"] = request_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.assistant_action_prefill import (
            AssistantActionPrefill,  # noqa: PLC0415
        )

        d = dict(src_dict)
        kind = AssistantActionKind(d.pop("kind"))

        title = d.pop("title")

        path = d.pop("path")

        _prefill = d.pop("prefill", UNSET)
        prefill: AssistantActionPrefill | Unset
        if isinstance(_prefill, Unset):
            prefill = UNSET
        else:
            prefill = AssistantActionPrefill.from_dict(_prefill)

        def _parse_output_port_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                output_port_id_type_0 = UUID(data)

                return output_port_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        output_port_id = _parse_output_port_id(d.pop("output_port_id", UNSET))

        def _parse_data_product_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                data_product_id_type_0 = UUID(data)

                return data_product_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        data_product_id = _parse_data_product_id(d.pop("data_product_id", UNSET))

        def _parse_request_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                request_id_type_0 = UUID(data)

                return request_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        request_id = _parse_request_id(d.pop("request_id", UNSET))

        assistant_action = cls(
            kind=kind,
            title=title,
            path=path,
            prefill=prefill,
            output_port_id=output_port_id,
            data_product_id=data_product_id,
            request_id=request_id,
        )

        assistant_action.additional_properties = d
        return assistant_action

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
