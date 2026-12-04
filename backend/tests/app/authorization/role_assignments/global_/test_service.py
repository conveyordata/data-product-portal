from datetime import datetime, timezone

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
from tests.admin_util import privileged_role
from tests.factories import GlobalRoleAssignmentFactory, RoleFactory, UserFactory
from tests.session_util import commit


class TestRoleAssignmentService:
    @pytest.mark.parametrize(
        "change",
        [
            lambda service, id_, actor: service.update_assignment(
                UpdateGlobalRoleAssignment(id=id_, decision=DecisionStatus.APPROVED),
                actor=actor,
            ),
            lambda service, id_, actor: service.delete_assignment(id_, actor=actor),
        ],
        ids=["update", "delete"],
    )
    def test_change__checks_the_role_it_finds_after_the_lock(self, session, change):
        assignment, actor = _pending_assignment_whose_role_turns_privileged(session)

        with pytest.raises(HTTPException) as error:
            change(RoleAssignmentService(session), assignment.id, actor)

        assert error.value.status_code == 403

    def test_update_assignment__refuses_a_decision_made_before_the_lock(self, session):
        assignment = GlobalRoleAssignmentFactory(
            identity_id=UserFactory().id,
            role_id=RoleFactory(scope=Scope.GLOBAL).id,
            decision=DecisionStatus.PENDING,
        )
        actor = UserFactory()
        loaded = session.get(GlobalRoleAssignment, assignment.id)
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

        assert error.value.status_code == 409

    @pytest.mark.parametrize(
        ("decision", "has_rule"),
        [(DecisionStatus.APPROVED, True), (DecisionStatus.DENIED, False)],
    )
    def test_update_assignment__adds_the_rule_only_when_approved(
        self, session, policies, decision, has_rule
    ):
        assignment = _assignment(DecisionStatus.PENDING)

        RoleAssignmentService(session).update_assignment(
            UpdateGlobalRoleAssignment(id=assignment.id, decision=decision),
            actor=UserFactory(),
        )
        commit(session)

        assert _has_rule(policies, assignment, assignment.role_id) is has_rule

    def test_update_assignment__swaps_the_rule_when_the_role_changes(
        self, session, policies
    ):
        assignment = _assignment(DecisionStatus.APPROVED)
        old_role_id = assignment.role_id
        new_role = RoleFactory(scope=Scope.GLOBAL)

        RoleAssignmentService(session).update_assignment(
            UpdateGlobalRoleAssignment(id=assignment.id, role_id=new_role.id),
            actor=UserFactory(),
        )
        commit(session)

        assert not _has_rule(policies, assignment, old_role_id)
        assert _has_rule(policies, assignment, new_role.id)

    def test_delete_assignment__removes_the_rule(self, session, policies):
        assignment = _assignment(DecisionStatus.APPROVED)
        identity_id, role_id = assignment.identity_id, assignment.role_id
        assert policies.has_global_role(user_id=str(identity_id), role_id=str(role_id))

        RoleAssignmentService(session).delete_assignment(
            assignment.id, actor=UserFactory()
        )
        commit(session)

        assert not policies.has_global_role(
            user_id=str(identity_id), role_id=str(role_id)
        )

    def test_update_assignment__role_change_for_deactivated_user_is_refused(
        self, session
    ):
        user = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))
        assignment = GlobalRoleAssignmentFactory(
            identity_id=user.id, role_id=RoleFactory(scope=Scope.GLOBAL).id
        )
        request = UpdateGlobalRoleAssignment(
            id=assignment.id, role_id=RoleFactory(scope=Scope.GLOBAL).id
        )

        with pytest.raises(HTTPException) as exc_info:
            RoleAssignmentService(session).update_assignment(
                request, actor=UserFactory()
            )

        assert exc_info.value.status_code == 400


def _assignment(decision: DecisionStatus):
    return GlobalRoleAssignmentFactory(
        identity_id=UserFactory().id,
        role_id=RoleFactory(scope=Scope.GLOBAL).id,
        decision=decision,
    )


def _has_rule(policies, assignment, role_id) -> bool:
    return policies.has_global_role(
        user_id=str(assignment.identity_id), role_id=str(role_id)
    )


def _pending_assignment_whose_role_turns_privileged(session):
    assignment = GlobalRoleAssignmentFactory(
        identity_id=UserFactory().id,
        role_id=RoleFactory(scope=Scope.GLOBAL).id,
        decision=DecisionStatus.PENDING,
    )
    privileged = privileged_role()
    actor = UserFactory()
    loaded = session.get(GlobalRoleAssignment, assignment.id)
    session.execute(
        update(GlobalRoleAssignment)
        .where(GlobalRoleAssignment.id == assignment.id)
        .values(role_id=privileged.id)
        .execution_options(synchronize_session=False)
    )
    return loaded, actor
