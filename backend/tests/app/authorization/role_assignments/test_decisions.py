from dataclasses import dataclass
from typing import Any, Callable

import pytest
from fastapi import HTTPException
from sqlalchemy import update

from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.data_product.schema import (
    UpdateDataProductRoleAssignment,
)
from app.authorization.role_assignments.data_product.service import (
    RoleAssignmentService as DataProductRoleAssignmentService,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.output_port.model import (
    DatasetRoleAssignment,
)
from app.authorization.role_assignments.output_port.schema import (
    UpdateOutputPortRoleAssignment,
)
from app.authorization.role_assignments.output_port.service import (
    RoleAssignmentService as OutputPortRoleAssignmentService,
)
from app.authorization.roles.schema import Scope
from app.core.authz.rules import ResourceRole
from tests.factories import (
    AdminElevationFactory,
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DatasetRoleAssignmentFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import commit, row_lock_modes, seed_rules


@dataclass(frozen=True)
class _Kind:
    service: Any
    model: Any
    update: Any
    assignment_factory: Callable[..., Any]
    resource_factory: Callable[..., Any]
    identity_field: str
    resource_field: str
    scope: Scope


KINDS = [
    pytest.param(
        _Kind(
            DataProductRoleAssignmentService,
            DataProductRoleAssignment,
            UpdateDataProductRoleAssignment,
            DataProductRoleAssignmentFactory,
            DataProductFactory,
            "identity_id",
            "data_product_id",
            Scope.DATA_PRODUCT,
        ),
        id="data_product",
    ),
    pytest.param(
        _Kind(
            OutputPortRoleAssignmentService,
            DatasetRoleAssignment,
            UpdateOutputPortRoleAssignment,
            DatasetRoleAssignmentFactory,
            OutputPortFactory,
            "user_id",
            "output_port_id",
            Scope.DATASET,
        ),
        id="output_port",
    ),
]


@pytest.mark.parametrize("kind", KINDS)
class TestRoleAssignmentDecisions:
    @pytest.mark.parametrize(
        ("decision", "has_rule"),
        [(DecisionStatus.APPROVED, True), (DecisionStatus.DENIED, False)],
    )
    def test_update_assignment__adds_the_rule_only_when_approved(
        self, session, policies, kind, decision, has_rule
    ):
        assignment = _assignment(kind, DecisionStatus.PENDING)

        kind.service(session).update_assignment(
            kind.update(id=assignment.id, decision=decision), actor=UserFactory()
        )
        commit(session)

        assert _has_rule(policies, kind, assignment, assignment.role_id) is has_rule

    def test_update_assignment__adds_no_rule_when_rolled_back(
        self, session, policies, kind
    ):
        assignment = _assignment(kind, DecisionStatus.PENDING)

        kind.service(session).update_assignment(
            kind.update(id=assignment.id, decision=DecisionStatus.APPROVED),
            actor=UserFactory(),
        )
        session.rollback()
        commit(session)

        assert not _has_rule(policies, kind, assignment, assignment.role_id)

    def test_update_assignment__swaps_the_rule_when_the_role_changes(
        self, session, policies, kind
    ):
        assignment = _assignment(kind, DecisionStatus.APPROVED)
        old_role_id = assignment.role_id
        new_role = RoleFactory(scope=kind.scope)

        kind.service(session).update_assignment(
            kind.update(id=assignment.id, role_id=new_role.id), actor=UserFactory()
        )
        commit(session)

        assert not _has_rule(policies, kind, assignment, old_role_id)
        assert _has_rule(policies, kind, assignment, new_role.id)

    def test_update_assignment__adds_no_rule_for_a_pending_role_change(
        self, session, policies, kind
    ):
        assignment = _assignment(kind, DecisionStatus.PENDING)
        new_role = RoleFactory(scope=kind.scope)

        kind.service(session).update_assignment(
            kind.update(id=assignment.id, role_id=new_role.id), actor=UserFactory()
        )

        assert not _has_rule(policies, kind, assignment, new_role.id)

    def test_update_assignment__refuses_a_decision_made_before_the_lock(
        self, session, kind
    ):
        assignment = _assignment(kind, DecisionStatus.PENDING)
        actor = UserFactory()
        loaded = kind.service(session).get_assignment(assignment.id)
        session.execute(
            update(kind.model)
            .where(kind.model.id == assignment.id)
            .values(decision=DecisionStatus.DENIED)
            .execution_options(synchronize_session=False)
        )

        with pytest.raises(HTTPException) as error:
            kind.service(session).update_assignment(
                kind.update(id=loaded.id, decision=DecisionStatus.APPROVED),
                actor=actor,
            )

        assert error.value.status_code == 409

    def test_update_assignment__locks_the_assignment(self, session, kind):
        assignment = _assignment(kind, DecisionStatus.DENIED)

        with pytest.raises(HTTPException):
            kind.service(session).update_assignment(
                kind.update(id=assignment.id, decision=DecisionStatus.APPROVED),
                actor=UserFactory(),
            )

        assert "For Update" in row_lock_modes(
            session, kind.model.__table__, assignment.id
        )

    def test_submit__approves_for_an_admin(self, session, kind):
        assignment = _assignment(kind, DecisionStatus.PENDING)
        admin = UserFactory()
        AdminElevationFactory(user_id=admin.id)

        approvers = kind.service(session).submit(assignment, actor=admin)

        assert approvers == ()
        assert (
            kind.service(session).get_assignment(assignment.id).decision
            == DecisionStatus.APPROVED
        )

    def test_submit__leaves_others_pending(self, session, kind):
        assignment = _assignment(kind, DecisionStatus.PENDING)

        approvers = kind.service(session).submit(assignment, actor=UserFactory())

        assert list(approvers) == []
        assert (
            kind.service(session).get_assignment(assignment.id).decision
            == DecisionStatus.PENDING
        )

    def test_delete_assignment__removes_the_rule(self, session, policies, kind):
        assignment = _assignment(kind, DecisionStatus.APPROVED)
        assert _has_rule(policies, kind, assignment, assignment.role_id)
        session.expunge(assignment)

        kind.service(session).delete_assignment(assignment.id)
        commit(session)

        assert not _has_rule(policies, kind, assignment, assignment.role_id)

    def test_delete_assignment__removes_the_rule_of_an_approval_made_before_the_lock(
        self, session, policies, kind
    ):
        assignment = _assignment(kind, DecisionStatus.PENDING)
        loaded = kind.service(session).get_assignment(assignment.id)
        assert loaded.decision == DecisionStatus.PENDING
        session.execute(
            update(kind.model)
            .where(kind.model.id == assignment.id)
            .values(decision=DecisionStatus.APPROVED)
            .execution_options(synchronize_session=False)
        )
        seed_rules(
            ResourceRole(
                getattr(assignment, kind.identity_field),
                assignment.role_id,
                getattr(assignment, kind.resource_field),
            )
        )
        session.expunge(assignment)

        kind.service(session).delete_assignment(loaded.id)
        commit(session)

        assert not _has_rule(policies, kind, assignment, assignment.role_id)


def _assignment(kind: _Kind, decision: DecisionStatus):
    return kind.assignment_factory(
        **{
            kind.resource_field: kind.resource_factory().id,
            kind.identity_field: UserFactory().id,
            "role_id": RoleFactory(scope=kind.scope).id,
            "decision": decision,
        }
    )


def _has_rule(policies, kind: _Kind, assignment, role_id) -> bool:
    return policies.has_resource_role(
        user_id=str(getattr(assignment, kind.identity_field)),
        role_id=str(role_id),
        resource_id=str(getattr(assignment, kind.resource_field)),
    )
