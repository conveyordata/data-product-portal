from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.access_duration_type import AccessDurationType
from ..models.allowed_consumers import AllowedConsumers
from ..models.data_quality_status import DataQualityStatus
from ..models.output_port_status import OutputPortStatus
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.access_mode import AccessMode
    from ..models.data_product_life_cycle import DataProductLifeCycle
    from ..models.domain import Domain
    from ..models.output_port_access_type import OutputPortAccessType
    from ..models.tag import Tag


T = TypeVar("T", bound="GetOutputPortsResponseItem")


@_attrs_define
class GetOutputPortsResponseItem:
    """
    Attributes:
        id (UUID):
        namespace (str):
        name (str):
        description (str):
        status (OutputPortStatus):
        usage (None | str):
        access_type (OutputPortAccessType):
        data_product_access_duration_type (AccessDurationType):
        exploration_access_duration_type (AccessDurationType):
        identity_access_duration_type (AccessDurationType):
        data_product_id (UUID):
        tags (list[Tag]):
        domain (Domain):
        lifecycle (DataProductLifeCycle | None):
        access_modes (list[AccessMode]):
        abstract_data_product_count (int):
        technical_assets_count (int):
        data_product_name (str):
        allowed_consumers (AllowedConsumers):
        data_quality_status (DataQualityStatus | None | Unset):
    """

    id: UUID
    namespace: str
    name: str
    description: str
    status: OutputPortStatus
    usage: None | str
    access_type: OutputPortAccessType
    data_product_access_duration_type: AccessDurationType
    exploration_access_duration_type: AccessDurationType
    identity_access_duration_type: AccessDurationType
    data_product_id: UUID
    tags: list[Tag]
    domain: Domain
    lifecycle: DataProductLifeCycle | None
    access_modes: list[AccessMode]
    abstract_data_product_count: int
    technical_assets_count: int
    data_product_name: str
    allowed_consumers: AllowedConsumers
    data_quality_status: DataQualityStatus | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.data_product_life_cycle import (
            DataProductLifeCycle,  # noqa: PLC0415
        )

        id = str(self.id)

        namespace = self.namespace

        name = self.name

        description = self.description

        status = self.status.value

        usage: None | str
        usage = self.usage

        access_type = self.access_type.to_dict()

        data_product_access_duration_type = self.data_product_access_duration_type.value

        exploration_access_duration_type = self.exploration_access_duration_type.value

        identity_access_duration_type = self.identity_access_duration_type.value

        data_product_id = str(self.data_product_id)

        tags = []
        for tags_item_data in self.tags:
            tags_item = tags_item_data.to_dict()
            tags.append(tags_item)

        domain = self.domain.to_dict()

        lifecycle: dict[str, Any] | None
        if isinstance(self.lifecycle, DataProductLifeCycle):
            lifecycle = self.lifecycle.to_dict()
        else:
            lifecycle = self.lifecycle

        access_modes = []
        for access_modes_item_data in self.access_modes:
            access_modes_item = access_modes_item_data.to_dict()
            access_modes.append(access_modes_item)

        abstract_data_product_count = self.abstract_data_product_count

        technical_assets_count = self.technical_assets_count

        data_product_name = self.data_product_name

        allowed_consumers = self.allowed_consumers.value

        data_quality_status: None | str | Unset
        if isinstance(self.data_quality_status, Unset):
            data_quality_status = UNSET
        elif isinstance(self.data_quality_status, DataQualityStatus):
            data_quality_status = self.data_quality_status.value
        else:
            data_quality_status = self.data_quality_status

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "namespace": namespace,
                "name": name,
                "description": description,
                "status": status,
                "usage": usage,
                "access_type": access_type,
                "data_product_access_duration_type": data_product_access_duration_type,
                "exploration_access_duration_type": exploration_access_duration_type,
                "identity_access_duration_type": identity_access_duration_type,
                "data_product_id": data_product_id,
                "tags": tags,
                "domain": domain,
                "lifecycle": lifecycle,
                "access_modes": access_modes,
                "abstract_data_product_count": abstract_data_product_count,
                "technical_assets_count": technical_assets_count,
                "data_product_name": data_product_name,
                "allowed_consumers": allowed_consumers,
            }
        )
        if data_quality_status is not UNSET:
            field_dict["data_quality_status"] = data_quality_status

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.access_mode import AccessMode  # noqa: PLC0415
        from ..models.data_product_life_cycle import (
            DataProductLifeCycle,  # noqa: PLC0415
        )
        from ..models.domain import Domain  # noqa: PLC0415
        from ..models.output_port_access_type import (
            OutputPortAccessType,  # noqa: PLC0415
        )
        from ..models.tag import Tag  # noqa: PLC0415

        d = dict(src_dict)
        id = UUID(d.pop("id"))

        namespace = d.pop("namespace")

        name = d.pop("name")

        description = d.pop("description")

        status = OutputPortStatus(d.pop("status"))

        def _parse_usage(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        usage = _parse_usage(d.pop("usage"))

        access_type = OutputPortAccessType.from_dict(d.pop("access_type"))

        data_product_access_duration_type = AccessDurationType(
            d.pop("data_product_access_duration_type")
        )

        exploration_access_duration_type = AccessDurationType(
            d.pop("exploration_access_duration_type")
        )

        identity_access_duration_type = AccessDurationType(
            d.pop("identity_access_duration_type")
        )

        data_product_id = UUID(d.pop("data_product_id"))

        tags = []
        _tags = d.pop("tags")
        for tags_item_data in _tags:
            tags_item = Tag.from_dict(tags_item_data)

            tags.append(tags_item)

        domain = Domain.from_dict(d.pop("domain"))

        def _parse_lifecycle(data: object) -> DataProductLifeCycle | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                lifecycle_type_0 = DataProductLifeCycle.from_dict(data)

                return lifecycle_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(DataProductLifeCycle | None, data)

        lifecycle = _parse_lifecycle(d.pop("lifecycle"))

        access_modes = []
        _access_modes = d.pop("access_modes")
        for access_modes_item_data in _access_modes:
            access_modes_item = AccessMode.from_dict(access_modes_item_data)

            access_modes.append(access_modes_item)

        abstract_data_product_count = d.pop("abstract_data_product_count")

        technical_assets_count = d.pop("technical_assets_count")

        data_product_name = d.pop("data_product_name")

        allowed_consumers = AllowedConsumers(d.pop("allowed_consumers"))

        def _parse_data_quality_status(
            data: object,
        ) -> DataQualityStatus | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                data_quality_status_type_0 = DataQualityStatus(data)

                return data_quality_status_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(DataQualityStatus | None | Unset, data)

        data_quality_status = _parse_data_quality_status(
            d.pop("data_quality_status", UNSET)
        )

        get_output_ports_response_item = cls(
            id=id,
            namespace=namespace,
            name=name,
            description=description,
            status=status,
            usage=usage,
            access_type=access_type,
            data_product_access_duration_type=data_product_access_duration_type,
            exploration_access_duration_type=exploration_access_duration_type,
            identity_access_duration_type=identity_access_duration_type,
            data_product_id=data_product_id,
            tags=tags,
            domain=domain,
            lifecycle=lifecycle,
            access_modes=access_modes,
            abstract_data_product_count=abstract_data_product_count,
            technical_assets_count=technical_assets_count,
            data_product_name=data_product_name,
            allowed_consumers=allowed_consumers,
            data_quality_status=data_quality_status,
        )

        get_output_ports_response_item.additional_properties = d
        return get_output_ports_response_item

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
