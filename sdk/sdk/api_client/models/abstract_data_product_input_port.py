from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.input_port_status import InputPortStatus
from ..models.renewal_status import RenewalStatus
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.input_port_request_base import InputPortRequestBase
    from ..models.output_port import OutputPort


T = TypeVar("T", bound="AbstractDataProductInputPort")


@_attrs_define
class AbstractDataProductInputPort:
    """
    Attributes:
        id (UUID):
        status (InputPortStatus):
        current_request (InputPortRequestBase):
        output_port_id (UUID):
        output_port (OutputPort):
        renewal_status (None | RenewalStatus | Unset):
        pending_requested_by_id (None | Unset | UUID):
    """

    id: UUID
    status: InputPortStatus
    current_request: InputPortRequestBase
    output_port_id: UUID
    output_port: OutputPort
    renewal_status: None | RenewalStatus | Unset = UNSET
    pending_requested_by_id: None | Unset | UUID = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        status = self.status.value

        current_request = self.current_request.to_dict()

        output_port_id = str(self.output_port_id)

        output_port = self.output_port.to_dict()

        renewal_status: None | str | Unset
        if isinstance(self.renewal_status, Unset):
            renewal_status = UNSET
        elif isinstance(self.renewal_status, RenewalStatus):
            renewal_status = self.renewal_status.value
        else:
            renewal_status = self.renewal_status

        pending_requested_by_id: None | str | Unset
        if isinstance(self.pending_requested_by_id, Unset):
            pending_requested_by_id = UNSET
        elif isinstance(self.pending_requested_by_id, UUID):
            pending_requested_by_id = str(self.pending_requested_by_id)
        else:
            pending_requested_by_id = self.pending_requested_by_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "status": status,
                "current_request": current_request,
                "output_port_id": output_port_id,
                "output_port": output_port,
            }
        )
        if renewal_status is not UNSET:
            field_dict["renewal_status"] = renewal_status
        if pending_requested_by_id is not UNSET:
            field_dict["pending_requested_by_id"] = pending_requested_by_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.input_port_request_base import (
            InputPortRequestBase,  # noqa: PLC0415
        )
        from ..models.output_port import OutputPort  # noqa: PLC0415

        d = dict(src_dict)
        id = UUID(d.pop("id"))

        status = InputPortStatus(d.pop("status"))

        current_request = InputPortRequestBase.from_dict(d.pop("current_request"))

        output_port_id = UUID(d.pop("output_port_id"))

        output_port = OutputPort.from_dict(d.pop("output_port"))

        def _parse_renewal_status(data: object) -> None | RenewalStatus | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                renewal_status_type_0 = RenewalStatus(data)

                return renewal_status_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | RenewalStatus | Unset, data)

        renewal_status = _parse_renewal_status(d.pop("renewal_status", UNSET))

        def _parse_pending_requested_by_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                pending_requested_by_id_type_0 = UUID(data)

                return pending_requested_by_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        pending_requested_by_id = _parse_pending_requested_by_id(
            d.pop("pending_requested_by_id", UNSET)
        )

        abstract_data_product_input_port = cls(
            id=id,
            status=status,
            current_request=current_request,
            output_port_id=output_port_id,
            output_port=output_port,
            renewal_status=renewal_status,
            pending_requested_by_id=pending_requested_by_id,
        )

        abstract_data_product_input_port.additional_properties = d
        return abstract_data_product_input_port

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
