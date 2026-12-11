from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="DataProductUpdate")


@_attrs_define
class DataProductUpdate:
    """
    Attributes:
        name (str):
        namespace (str):
        description (str):
        type_id (UUID):
        lifecycle_id (UUID):
        about (None | str | Unset):
        tag_ids (list[UUID] | Unset):
        environment_ids (list[UUID] | None | Unset):
        domain_id (None | Unset | UUID): DEPRECATED: Use 'PUT /api/v2/data_products/{id}/domain' instead. Rejected when
            it differs from the current Domain.
    """

    name: str
    namespace: str
    description: str
    type_id: UUID
    lifecycle_id: UUID
    about: None | str | Unset = UNSET
    tag_ids: list[UUID] | Unset = UNSET
    environment_ids: list[UUID] | None | Unset = UNSET
    domain_id: None | Unset | UUID = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        namespace = self.namespace

        description = self.description

        type_id = str(self.type_id)

        lifecycle_id = str(self.lifecycle_id)

        about: None | str | Unset
        if isinstance(self.about, Unset):
            about = UNSET
        else:
            about = self.about

        tag_ids: list[str] | Unset = UNSET
        if not isinstance(self.tag_ids, Unset):
            tag_ids = []
            for tag_ids_item_data in self.tag_ids:
                tag_ids_item = str(tag_ids_item_data)
                tag_ids.append(tag_ids_item)

        environment_ids: list[str] | None | Unset
        if isinstance(self.environment_ids, Unset):
            environment_ids = UNSET
        elif isinstance(self.environment_ids, list):
            environment_ids = []
            for environment_ids_type_0_item_data in self.environment_ids:
                environment_ids_type_0_item = str(environment_ids_type_0_item_data)
                environment_ids.append(environment_ids_type_0_item)

        else:
            environment_ids = self.environment_ids

        domain_id: None | str | Unset
        if isinstance(self.domain_id, Unset):
            domain_id = UNSET
        elif isinstance(self.domain_id, UUID):
            domain_id = str(self.domain_id)
        else:
            domain_id = self.domain_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "namespace": namespace,
                "description": description,
                "type_id": type_id,
                "lifecycle_id": lifecycle_id,
            }
        )
        if about is not UNSET:
            field_dict["about"] = about
        if tag_ids is not UNSET:
            field_dict["tag_ids"] = tag_ids
        if environment_ids is not UNSET:
            field_dict["environment_ids"] = environment_ids
        if domain_id is not UNSET:
            field_dict["domain_id"] = domain_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        namespace = d.pop("namespace")

        description = d.pop("description")

        type_id = UUID(d.pop("type_id"))

        lifecycle_id = UUID(d.pop("lifecycle_id"))

        def _parse_about(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        about = _parse_about(d.pop("about", UNSET))

        _tag_ids = d.pop("tag_ids", UNSET)
        tag_ids: list[UUID] | Unset = UNSET
        if _tag_ids is not UNSET:
            tag_ids = []
            for tag_ids_item_data in _tag_ids:
                tag_ids_item = UUID(tag_ids_item_data)

                tag_ids.append(tag_ids_item)

        def _parse_environment_ids(data: object) -> list[UUID] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                environment_ids_type_0 = []
                _environment_ids_type_0 = data
                for environment_ids_type_0_item_data in _environment_ids_type_0:
                    environment_ids_type_0_item = UUID(environment_ids_type_0_item_data)

                    environment_ids_type_0.append(environment_ids_type_0_item)

                return environment_ids_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[UUID] | None | Unset, data)

        environment_ids = _parse_environment_ids(d.pop("environment_ids", UNSET))

        def _parse_domain_id(data: object) -> None | Unset | UUID:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                domain_id_type_0 = UUID(data)

                return domain_id_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(None | Unset | UUID, data)

        domain_id = _parse_domain_id(d.pop("domain_id", UNSET))

        data_product_update = cls(
            name=name,
            namespace=namespace,
            description=description,
            type_id=type_id,
            lifecycle_id=lifecycle_id,
            about=about,
            tag_ids=tag_ids,
            environment_ids=environment_ids,
            domain_id=domain_id,
        )

        data_product_update.additional_properties = d
        return data_product_update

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
