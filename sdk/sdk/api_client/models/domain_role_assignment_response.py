from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.domain import Domain
    from ..models.group_identity import GroupIdentity
    from ..models.machine_user_identity import MachineUserIdentity
    from ..models.role import Role
    from ..models.user_identity import UserIdentity


T = TypeVar("T", bound="DomainRoleAssignmentResponse")


@_attrs_define
class DomainRoleAssignmentResponse:
    """
    Attributes:
        id (UUID):
        domain (Domain):
        identity (GroupIdentity | MachineUserIdentity | UserIdentity):
        role (Role):
    """

    id: UUID
    domain: Domain
    identity: GroupIdentity | MachineUserIdentity | UserIdentity
    role: Role
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.group_identity import GroupIdentity  # noqa: PLC0415
        from ..models.user_identity import UserIdentity  # noqa: PLC0415

        id = str(self.id)

        domain = self.domain.to_dict()

        identity: dict[str, Any]
        if isinstance(self.identity, UserIdentity):
            identity = self.identity.to_dict()
        elif isinstance(self.identity, GroupIdentity):
            identity = self.identity.to_dict()
        else:
            identity = self.identity.to_dict()

        role = self.role.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "domain": domain,
                "identity": identity,
                "role": role,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.domain import Domain  # noqa: PLC0415
        from ..models.group_identity import GroupIdentity  # noqa: PLC0415
        from ..models.machine_user_identity import MachineUserIdentity  # noqa: PLC0415
        from ..models.role import Role  # noqa: PLC0415
        from ..models.user_identity import UserIdentity  # noqa: PLC0415

        d = dict(src_dict)
        id = UUID(d.pop("id"))

        domain = Domain.from_dict(d.pop("domain"))

        def _parse_identity(
            data: object,
        ) -> GroupIdentity | MachineUserIdentity | UserIdentity:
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
            if not isinstance(data, dict):
                raise TypeError()
            componentsschemas_identity_get_type_2 = MachineUserIdentity.from_dict(data)

            return componentsschemas_identity_get_type_2

        identity = _parse_identity(d.pop("identity"))

        role = Role.from_dict(d.pop("role"))

        domain_role_assignment_response = cls(
            id=id,
            domain=domain,
            identity=identity,
            role=role,
        )

        domain_role_assignment_response.additional_properties = d
        return domain_role_assignment_response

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
