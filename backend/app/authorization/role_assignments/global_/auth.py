from dataclasses import dataclass
from typing import Optional
from uuid import UUID

from app.authorization.role_assignments.auth import AuthAssignment
from app.core.authz.authorization import CasbinPolicies

from .schema import GlobalRoleAssignment


@dataclass
class _GlobalAuthAssignment(AuthAssignment):
    user_id: UUID
    role_id: UUID
    previous_role_id: Optional[UUID] = None


class GlobalAuthAssignment(_GlobalAuthAssignment):
    """Dataclass to pass values separate from the DB session."""

    def __init__(
        self,
        assignment: GlobalRoleAssignment,
        *,
        previous_role_id: Optional[UUID] = None,
    ) -> None:
        super().__init__(
            user_id=assignment.identity_id,
            role_id=assignment.role_id,
            previous_role_id=previous_role_id,
        )

    def add(self) -> bool:
        return CasbinPolicies().assign_global_role(
            user_id=str(self.user_id), role_id=str(self.role_id)
        )

    def remove(self) -> bool:
        return CasbinPolicies().revoke_global_role(
            user_id=str(self.user_id), role_id=str(self.role_id)
        )

    def swap(self) -> tuple[bool, bool]:
        if self.previous_role_id is None:
            raise ValueError("Cannot swap roles without a previous role")

        policies = CasbinPolicies()
        revoke = policies.revoke_global_role(
            user_id=str(self.user_id), role_id=str(self.previous_role_id)
        )
        assign = policies.assign_global_role(
            user_id=str(self.user_id), role_id=str(self.role_id)
        )
        return revoke, assign
