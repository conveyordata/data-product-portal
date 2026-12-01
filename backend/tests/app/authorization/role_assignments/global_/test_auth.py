from typing import TYPE_CHECKING

import pytest

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.auth import GlobalAuthAssignment
from app.authorization.roles.schema import Role, Scope
from app.core.authz import CasbinPolicies
from tests.factories import GlobalRoleAssignmentFactory, RoleFactory, UserFactory

if TYPE_CHECKING:
    from app.authorization.role_assignments.global_.schema import GlobalRoleAssignment
    from app.users.schema import User


class TestAuth:
    def test_add(self, policies: CasbinPolicies):
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.GLOBAL)
        assert not policies.has_global_role(user_id=str(user.id), role_id=str(role.id))
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            decision=DecisionStatus.APPROVED,
        )

        assert policies.has_global_role(user_id=str(user.id), role_id=str(role.id))

    def test_remove(self, policies: CasbinPolicies):
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.GLOBAL)
        assert not policies.has_global_role(user_id=str(user.id), role_id=str(role.id))
        assignment: GlobalRoleAssignment = GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            decision=DecisionStatus.APPROVED,
        )

        assert policies.has_global_role(user_id=str(user.id), role_id=str(role.id))
        GlobalAuthAssignment(assignment).remove()
        assert not policies.has_global_role(user_id=str(user.id), role_id=str(role.id))

    @pytest.mark.seeds_casbin
    def test_swap(self, policies: CasbinPolicies):
        user: User = UserFactory()
        role: Role = RoleFactory(scope=Scope.GLOBAL)

        assignment: GlobalRoleAssignment = GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
            decision=DecisionStatus.APPROVED,
        )

        GlobalAuthAssignment(assignment).add()
        other: Role = RoleFactory(scope=Scope.GLOBAL)

        assignment.role_id = other.id
        GlobalAuthAssignment(assignment, previous_role_id=role.id).swap()

        assert not policies.has_global_role(user_id=str(user.id), role_id=str(role.id))
        assert policies.has_global_role(user_id=str(user.id), role_id=str(other.id))
