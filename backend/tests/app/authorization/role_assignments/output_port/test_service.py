import pytest

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.output_port.schema import (
    UpdateOutputPortRoleAssignment,
)
from app.authorization.role_assignments.output_port.service import RoleAssignmentService
from app.authorization.roles.schema import Scope
from app.core.authz import Action
from tests.factories import (
    DatasetRoleAssignmentFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)


class TestDatasetRoleAssignmentsService:
    def test_user_has_permission(self, session):
        service = RoleAssignmentService(db=session)
        dataset = OutputPortFactory()
        action = Action.OUTPUT_PORT__READ_INTEGRATIONS

        authorized_users = service.users_with_authz_action(
            dataset_id=dataset.id,
            action=action,
        )
        assert len(authorized_users) == 0

        user = UserFactory()
        role = RoleFactory(scope=Scope.DATASET, permissions=[action])
        DatasetRoleAssignmentFactory(
            output_port_id=dataset.id, user_id=user.id, role_id=role.id
        )

        authorized_users = service.users_with_authz_action(
            dataset_id=dataset.id,
            action=action,
        )
        assert user.id in (auth_user.id for auth_user in authorized_users)


class TestCasbinSync:
    @pytest.mark.parametrize(
        ("decision", "has_rule"),
        [(DecisionStatus.APPROVED, True), (DecisionStatus.DENIED, False)],
    )
    def test_update_assignment__adds_the_rule_only_when_approved(
        self, session, policies, decision, has_rule
    ):
        assignment = _assignment(DecisionStatus.PENDING)

        RoleAssignmentService(session).update_assignment(
            UpdateOutputPortRoleAssignment(id=assignment.id, decision=decision),
            actor=UserFactory(),
        )

        assert _has_rule(policies, assignment, assignment.role_id) is has_rule

    def test_update_assignment__swaps_the_rule_when_the_role_changes(
        self, session, policies
    ):
        assignment = _assignment(DecisionStatus.APPROVED)
        old_role_id = assignment.role_id
        new_role = RoleFactory(scope=Scope.DATASET)

        RoleAssignmentService(session).update_assignment(
            UpdateOutputPortRoleAssignment(id=assignment.id, role_id=new_role.id),
            actor=UserFactory(),
        )

        assert not _has_rule(policies, assignment, old_role_id)
        assert _has_rule(policies, assignment, new_role.id)

    def test_update_assignment__keeps_the_rule_when_the_role_is_unchanged(
        self, session, policies
    ):
        assignment = _assignment(DecisionStatus.APPROVED)

        RoleAssignmentService(session).update_assignment(
            UpdateOutputPortRoleAssignment(
                id=assignment.id, role_id=assignment.role_id
            ),
            actor=UserFactory(),
        )

        assert _has_rule(policies, assignment, assignment.role_id)

    def test_update_assignment__adds_no_rule_for_a_pending_role_change(
        self, session, policies
    ):
        assignment = _assignment(DecisionStatus.PENDING)
        new_role = RoleFactory(scope=Scope.DATASET)

        RoleAssignmentService(session).update_assignment(
            UpdateOutputPortRoleAssignment(id=assignment.id, role_id=new_role.id),
            actor=UserFactory(),
        )

        assert not _has_rule(policies, assignment, new_role.id)

    def test_delete_assignment__removes_the_rule(self, session, policies):
        assignment = _assignment(DecisionStatus.APPROVED)
        assert _has_rule(policies, assignment, assignment.role_id)

        RoleAssignmentService(session).delete_assignment(assignment.id)

        assert not _has_rule(policies, assignment, assignment.role_id)


def _assignment(decision):
    return DatasetRoleAssignmentFactory(
        output_port_id=OutputPortFactory().id,
        user_id=UserFactory().id,
        role_id=RoleFactory(scope=Scope.DATASET).id,
        decision=decision,
    )


def _has_rule(policies, assignment, role_id):
    return policies.has_resource_role(
        user_id=str(assignment.user_id),
        role_id=str(role_id),
        resource_id=str(assignment.output_port_id),
    )
