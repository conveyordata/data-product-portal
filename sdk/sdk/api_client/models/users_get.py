from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.global_role_assignment_response import GlobalRoleAssignmentResponse


T = TypeVar("T", bound="UsersGet")


@_attrs_define
class UsersGet:
    """
    Attributes:
        id (UUID):
        email (str):
        external_id (str):
        first_name (str):
        last_name (str):
        has_seen_tour (bool):
        can_become_admin (bool):
        global_role (GlobalRoleAssignmentResponse | None):
        admin_expiry (datetime.datetime | None | Unset):
        deactivated_at (datetime.datetime | None | Unset):
    """

    id: UUID
    email: str
    external_id: str
    first_name: str
    last_name: str
    has_seen_tour: bool
    can_become_admin: bool
    global_role: GlobalRoleAssignmentResponse | None
    admin_expiry: datetime.datetime | None | Unset = UNSET
    deactivated_at: datetime.datetime | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.global_role_assignment_response import (
            GlobalRoleAssignmentResponse,  # noqa: PLC0415
        )

        id = str(self.id)

        email = self.email

        external_id = self.external_id

        first_name = self.first_name

        last_name = self.last_name

        has_seen_tour = self.has_seen_tour

        can_become_admin = self.can_become_admin

        global_role: dict[str, Any] | None
        if isinstance(self.global_role, GlobalRoleAssignmentResponse):
            global_role = self.global_role.to_dict()
        else:
            global_role = self.global_role

        admin_expiry: None | str | Unset
        if isinstance(self.admin_expiry, Unset):
            admin_expiry = UNSET
        elif isinstance(self.admin_expiry, datetime.datetime):
            admin_expiry = self.admin_expiry.isoformat()
        else:
            admin_expiry = self.admin_expiry

        deactivated_at: None | str | Unset
        if isinstance(self.deactivated_at, Unset):
            deactivated_at = UNSET
        elif isinstance(self.deactivated_at, datetime.datetime):
            deactivated_at = self.deactivated_at.isoformat()
        else:
            deactivated_at = self.deactivated_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "email": email,
                "external_id": external_id,
                "first_name": first_name,
                "last_name": last_name,
                "has_seen_tour": has_seen_tour,
                "can_become_admin": can_become_admin,
                "global_role": global_role,
            }
        )
        if admin_expiry is not UNSET:
            field_dict["admin_expiry"] = admin_expiry
        if deactivated_at is not UNSET:
            field_dict["deactivated_at"] = deactivated_at

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.global_role_assignment_response import (
            GlobalRoleAssignmentResponse,  # noqa: PLC0415
        )

        d = dict(src_dict)
        id = UUID(d.pop("id"))

        email = d.pop("email")

        external_id = d.pop("external_id")

        first_name = d.pop("first_name")

        last_name = d.pop("last_name")

        has_seen_tour = d.pop("has_seen_tour")

        can_become_admin = d.pop("can_become_admin")

        def _parse_global_role(data: object) -> GlobalRoleAssignmentResponse | None:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                global_role_type_0 = GlobalRoleAssignmentResponse.from_dict(data)

                return global_role_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(GlobalRoleAssignmentResponse | None, data)

        global_role = _parse_global_role(d.pop("global_role"))

        def _parse_admin_expiry(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                admin_expiry_type_0 = datetime.datetime.fromisoformat(data)

                return admin_expiry_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        admin_expiry = _parse_admin_expiry(d.pop("admin_expiry", UNSET))

        def _parse_deactivated_at(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                deactivated_at_type_0 = datetime.datetime.fromisoformat(data)

                return deactivated_at_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        deactivated_at = _parse_deactivated_at(d.pop("deactivated_at", UNSET))

        users_get = cls(
            id=id,
            email=email,
            external_id=external_id,
            first_name=first_name,
            last_name=last_name,
            has_seen_tour=has_seen_tour,
            can_become_admin=can_become_admin,
            global_role=global_role,
            admin_expiry=admin_expiry,
            deactivated_at=deactivated_at,
        )

        users_get.additional_properties = d
        return users_get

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
