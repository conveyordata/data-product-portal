import pytest
from fastapi import HTTPException
from sqlalchemy import update

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.role_assignments.global_.schema import (
    UpdateGlobalRoleAssignment,
)
from app.authorization.role_assignments.global_.service import RoleAssignmentService
from app.authorization.roles.schema import Scope
from app.core.authz.actions import AuthorizationAction
from tests.factories import GlobalRoleAssignmentFactory, RoleFactory, UserFactory


class TestRoleAssignmentService:
    def test_update_assignment__checks_the_role_it_finds_after_the_lock(self, session):
        assignment, actor = _pending_assignment_whose_role_turns_privileged(session)

        with pytest.raises(HTTPException) as error:
            RoleAssignmentService(session).update_assignment(
                UpdateGlobalRoleAssignment(
                    id=assignment.id, decision=DecisionStatus.APPROVED
                ),
                actor=actor,
            )

        assert error.value.status_code == 403

    def test_delete_assignment__checks_the_role_it_finds_after_the_lock(self, session):
        assignment, actor = _pending_assignment_whose_role_turns_privileged(session)

        with pytest.raises(HTTPException) as error:
            RoleAssignmentService(session).delete_assignment(assignment.id, actor=actor)

        assert error.value.status_code == 403

    def test_update_assignment__refuses_a_decision_made_before_the_lock(self, session):
        assignment = GlobalRoleAssignmentFactory(
            identity_id=UserFactory().id,
            role_id=RoleFactory(scope=Scope.GLOBAL).id,
            decision=DecisionStatus.PENDING,
        )
        actor = UserFactory()
        loaded = RoleAssignmentService(session).get_assignment(assignment.id)
        session.execute(
            update(GlobalRoleAssignment)
            .where(GlobalRoleAssignment.id == assignment.id)
            .values(decision=DecisionStatus.DENIED)
            .execution_options(synchronize_session=False)
        )

        with pytest.raises(HTTPException) as error:
            RoleAssignmentService(session).update_assignment(
                UpdateGlobalRoleAssignment(
                    id=loaded.id, decision=DecisionStatus.APPROVED
                ),
                actor=actor,
            )

        assert error.value.status_code == 422


def _pending_assignment_whose_role_turns_privileged(session):
    assignment = GlobalRoleAssignmentFactory(
        identity_id=UserFactory().id,
        role_id=RoleFactory(scope=Scope.GLOBAL).id,
        decision=DecisionStatus.PENDING,
    )
    privileged = RoleFactory(
        scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__BECOME_ADMIN]
    )
    actor = UserFactory()
    loaded = RoleAssignmentService(session).get_assignment(assignment.id)
    session.execute(
        update(GlobalRoleAssignment)
        .where(GlobalRoleAssignment.id == assignment.id)
        .values(role_id=privileged.id)
        .execution_options(synchronize_session=False)
    )
    return loaded, actor
