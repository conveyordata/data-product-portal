from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.assistant_action_kind import AssistantActionKind
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.assistant_access_mode import AssistantAccessMode


T = TypeVar("T", bound="AssistantAction")


@_attrs_define
class AssistantAction:
    """
    Attributes:
        kind (AssistantActionKind):
        title (str):
        output_port_id (None | Unset | UUID):
        data_product_id (None | Unset | UUID):
        request_id (None | Unset | UUID):
        access_modes (list[AssistantAccessMode] | Unset):
        linked_consumer_ids (list[UUID] | Unset):
    """

    kind: AssistantActionKind
    title: str
    output_port_id: None | Unset | UUID = UNSET
    data_product_id: None | Unset | UUID = UNSET
    request_id: None | Unset | UUID = UNSET
    access_modes: list[AssistantAccessMode] | Unset = UNSET
    linked_consumer_ids: list[UUID] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind.value

        title = self.title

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

        access_modes: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.access_modes, Unset):
            access_modes = []
            for access_modes_item_data in self.access_modes:
                access_modes_item = access_modes_item_data.to_dict()
                access_modes.append(access_modes_item)

        linked_consumer_ids: list[str] | Unset = UNSET
        if not isinstance(self.linked_consumer_ids, Unset):
            linked_consumer_ids = []
            for linked_consumer_ids_item_data in self.linked_consumer_ids:
                linked_consumer_ids_item = str(linked_consumer_ids_item_data)
                linked_consumer_ids.append(linked_consumer_ids_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "kind": kind,
                "title": title,
            }
        )
        if output_port_id is not UNSET:
            field_dict["output_port_id"] = output_port_id
        if data_product_id is not UNSET:
            field_dict["data_product_id"] = data_product_id
        if request_id is not UNSET:
            field_dict["request_id"] = request_id
        if access_modes is not UNSET:
            field_dict["access_modes"] = access_modes
        if linked_consumer_ids is not UNSET:
            field_dict["linked_consumer_ids"] = linked_consumer_ids

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.assistant_access_mode import AssistantAccessMode  # noqa: PLC0415

        d = dict(src_dict)
        kind = AssistantActionKind(d.pop("kind"))

        title = d.pop("title")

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

        _access_modes = d.pop("access_modes", UNSET)
        access_modes: list[AssistantAccessMode] | Unset = UNSET
        if _access_modes is not UNSET:
            access_modes = []
            for access_modes_item_data in _access_modes:
                access_modes_item = AssistantAccessMode.from_dict(
                    access_modes_item_data
                )

                access_modes.append(access_modes_item)

        _linked_consumer_ids = d.pop("linked_consumer_ids", UNSET)
        linked_consumer_ids: list[UUID] | Unset = UNSET
        if _linked_consumer_ids is not UNSET:
            linked_consumer_ids = []
            for linked_consumer_ids_item_data in _linked_consumer_ids:
                linked_consumer_ids_item = UUID(linked_consumer_ids_item_data)

                linked_consumer_ids.append(linked_consumer_ids_item)

        assistant_action = cls(
            kind=kind,
            title=title,
            output_port_id=output_port_id,
            data_product_id=data_product_id,
            request_id=request_id,
            access_modes=access_modes,
            linked_consumer_ids=linked_consumer_ids,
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
