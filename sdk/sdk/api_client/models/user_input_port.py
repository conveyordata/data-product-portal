from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.input_port_consumer_type import InputPortConsumerType
from ..models.renewal_status import RenewalStatus
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.abstract_data_product_info import AbstractDataProductInfo
    from ..models.group_identity import GroupIdentity
    from ..models.input_port_request_base import InputPortRequestBase
    from ..models.machine_user_identity import MachineUserIdentity
    from ..models.output_port import OutputPort
    from ..models.user_identity import UserIdentity


T = TypeVar("T", bound="UserInputPort")


@_attrs_define
class UserInputPort:
    """
    Attributes:
        id (UUID):
        consumer_type (InputPortConsumerType):
        output_port_id (UUID):
        output_port (OutputPort):
        current_request (InputPortRequestBase):
        consuming_abstract_data_product_id (None | Unset | UUID):
        consuming_abstract_data_product (AbstractDataProductInfo | None | Unset):
        consuming_identity_id (None | Unset | UUID):
        consuming_identity (GroupIdentity | MachineUserIdentity | None | Unset | UserIdentity):
        renewal_status (None | RenewalStatus | Unset):
    """

    id: UUID
    consumer_type: InputPortConsumerType
    output_port_id: UUID
    output_port: OutputPort
    current_request: InputPortRequestBase
    consuming_abstract_data_product_id: None | Unset | UUID = UNSET
    consuming_abstract_data_product: AbstractDataProductInfo | None | Unset = UNSET
    consuming_identity_id: None | Unset | UUID = UNSET
    consuming_identity: (
        GroupIdentity | MachineUserIdentity | None | Unset | UserIdentity
    ) = UNSET
    renewal_status: None | RenewalStatus | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.abstract_data_product_info import (
            AbstractDataProductInfo,  # noqa: PLC0415
        )
        from ..models.group_identity import GroupIdentity  # noqa: PLC0415
        from ..models.machine_user_identity import MachineUserIdentity  # noqa: PLC0415
        from ..models.user_identity import UserIdentity  # noqa: PLC0415

        id = str(self.id)

        consumer_type = self.consumer_type.value

        output_port_id = str(self.output_port_id)

        output_port = self.output_port.to_dict()

        current_request = self.current_request.to_dict()

        consuming_abstract_data_product_id: None | str | Unset
        if isinstance(self.consuming_abstract_data_product_id, Unset):
            consuming_abstract_data_product_id = UNSET
        elif isinstance(self.consuming_abstract_data_product_id, UUID):
            consuming_abstract_data_product_id = str(
                self.consuming_abstract_data_product_id
            )
        else:
            consuming_abstract_data_product_id = self.consuming_abstract_data_product_id

        consuming_abstract_data_product: dict[str, Any] | None | Unset
        if isinstance(self.consuming_abstract_data_product, Unset):
            consuming_abstract_data_product = UNSET
        elif isinstance(self.consuming_abstract_data_product, AbstractDataProductInfo):
            consuming_abstract_data_product = (
                self.consuming_abstract_data_product.to_dict()
            )
        else:
            consuming_abstract_data_product = self.consuming_abstract_data_product

        consuming_identity_id: None | str | Unset
        if isinstance(self.consuming_identity_id, Unset):
            consuming_identity_id = UNSET
        elif isinstance(self.consuming_identity_id, UUID):
            consuming_identity_id = str(self.consuming_identity_id)
        else:
            consuming_identity_id = self.consuming_identity_id

        consuming_identity: dict[str, Any] | None | Unset
        if isinstance(self.consuming_identity, Unset):
            consuming_identity = UNSET
        elif isinstance(self.consuming_identity, UserIdentity):
            consuming_identity = self.consuming_identity.to_dict()
        elif isinstance(self.consuming_identity, GroupIdentity):
            consuming_identity = self.consuming_identity.to_dict()
        elif isinstance(self.consuming_identity, MachineUserIdentity):
            consuming_identity = self.consuming_identity.to_dict()
        else:
            consuming_identity = self.consuming_identity

        renewal_status: None | str | Unset
        if isinstance(self.renewal_status, Unset):
            renewal_status = UNSET
        elif isinstance(self.renewal_status, RenewalStatus):
            renewal_status = self.renewal_status.value
        else:
            renewal_status = self.renewal_status

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "consumer_type": consumer_type,
                "output_port_id": output_port_id,
                "output_port": output_port,
                "current_request": current_request,
            }
        )
        if consuming_abstract_data_product_id is not UNSET:
            field_dict["consuming_abstract_data_product_id"] = (
                consuming_abstract_data_product_id
            )
        if consuming_abstract_data_product is not UNSET:
            field_dict["consuming_abstract_data_product"] = (
                consuming_abstract_data_product
            )
        if consuming_identity_id is not UNSET:
            field_dict["consuming_identity_id"] = consuming_identity_id
        if consuming_identity is not UNSET:
            field_dict["consuming_identity"] = consuming_identity
        if renewal_status is not UNSET:
            field_dict["renewal_status"] = renewal_status

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.abstract_data_product_info import (
            AbstractDataProductInfo,  # noqa: PLC0415
        )
        from ..models.group_identity import GroupIdentity  # noqa: PLC0415
        from ..models.input_port_request_base import (
            InputPortRequestBase,  # noqa: PLC0415
        )
        from ..models.machine_user_identity import MachineUserIdentity  # noqa: PLC0415
        from ..models.output_port import OutputPort  # noqa: PLC0415
        from ..models.user_identity import UserIdentity  # noqa: PLC0415

        d = dict(src_dict)
        id = UUID(d.pop("id"))

        consumer_type = InputPortConsumerType(d.pop("consumer_type"))

        output_port_id = UUID(d.pop("output_port_id"))

        output_port = OutputPort.from_dict(d.pop("output_port"))

        current_request = InputPortRequestBase.from_dict(d.pop("current_request"))

        def _parse_consuming_abstract_data_product_id(
            data: object,
        ) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                consuming_abstract_data_product_id_type_0 = UUID(data)

                return consuming_abstract_data_product_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        consuming_abstract_data_product_id = _parse_consuming_abstract_data_product_id(
            d.pop("consuming_abstract_data_product_id", UNSET)
        )

        def _parse_consuming_abstract_data_product(
            data: object,
        ) -> AbstractDataProductInfo | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                consuming_abstract_data_product_type_0 = (
                    AbstractDataProductInfo.from_dict(data)
                )

                return consuming_abstract_data_product_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(AbstractDataProductInfo | None | Unset, data)

        consuming_abstract_data_product = _parse_consuming_abstract_data_product(
            d.pop("consuming_abstract_data_product", UNSET)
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

        def _parse_consuming_identity(
            data: object,
        ) -> GroupIdentity | MachineUserIdentity | None | Unset | UserIdentity:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                componentsschemas_identity_get_type_0 = UserIdentity.from_dict(data)

                return componentsschemas_identity_get_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                componentsschemas_identity_get_type_1 = GroupIdentity.from_dict(data)

                return componentsschemas_identity_get_type_1
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                componentsschemas_identity_get_type_2 = MachineUserIdentity.from_dict(
                    data
                )

                return componentsschemas_identity_get_type_2
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(
                GroupIdentity | MachineUserIdentity | None | Unset | UserIdentity, data
            )

        consuming_identity = _parse_consuming_identity(
            d.pop("consuming_identity", UNSET)
        )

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

        user_input_port = cls(
            id=id,
            consumer_type=consumer_type,
            output_port_id=output_port_id,
            output_port=output_port,
            current_request=current_request,
            consuming_abstract_data_product_id=consuming_abstract_data_product_id,
            consuming_abstract_data_product=consuming_abstract_data_product,
            consuming_identity_id=consuming_identity_id,
            consuming_identity=consuming_identity,
            renewal_status=renewal_status,
        )

        user_input_port.additional_properties = d
        return user_input_port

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
