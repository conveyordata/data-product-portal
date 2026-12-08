from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DomainRoleAssignmentEvent")


@_attrs_define
class DomainRoleAssignmentEvent:
    """Fired on insert, update, and delete of a domain role assignment.

    Attributes:
        id (UUID):
        domain_id (UUID):
        identity_id (UUID):
    """

    id: UUID
    domain_id: UUID
    identity_id: UUID
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        domain_id = str(self.domain_id)

        identity_id = str(self.identity_id)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "domain_id": domain_id,
                "identity_id": identity_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = UUID(d.pop("id"))

        domain_id = UUID(d.pop("domain_id"))

        identity_id = UUID(d.pop("identity_id"))

        domain_role_assignment_event = cls(
            id=id,
            domain_id=domain_id,
            identity_id=identity_id,
        )

        domain_role_assignment_event.additional_properties = d
        return domain_role_assignment_event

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
