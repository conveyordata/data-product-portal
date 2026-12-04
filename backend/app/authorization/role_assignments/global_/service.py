from typing import Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.admin.eligibility import EligibilityCheck
from app.authorization.role_assignments.decisions import (
    ensure_can_decide,
    remove_approved_role,
    sync_approved_role,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.auth import GlobalAuthAssignment
from app.authorization.role_assignments.global_.model import (
    GlobalRoleAssignment as GlobalRoleAssignmentModel,
)
from app.authorization.role_assignments.global_.schema import (
    GlobalRoleAssignment,
    RoleAssignmentRequest,
    UpdateGlobalRoleAssignment,
)
from app.authorization.roles.model import Role as RoleModel
from app.authorization.roles.schema import Scope
from app.shared.model import naive_utc_now
from app.users.model import ensure_user_active
from app.users.schema import User


class RoleAssignmentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_assignments(
        self,
        *,
        identity_id: Optional[UUID] = None,
        role_id: Optional[UUID] = None,
        decision: Optional[DecisionStatus] = None,
    ) -> Sequence[GlobalRoleAssignment]:
        query = select(GlobalRoleAssignmentModel)

        if identity_id is not None:
            query = query.where(GlobalRoleAssignmentModel.identity_id == identity_id)
        if role_id is not None:
            query = query.where(GlobalRoleAssignmentModel.role_id == role_id)
        if decision is not None:
            query = query.where(GlobalRoleAssignmentModel.decision == decision)

        return self.db.scalars(query).all()

    def create_assignment(
        self, request: RoleAssignmentRequest, *, actor: User
    ) -> GlobalRoleAssignment:
        self.ensure_is_global_scope(request.role_id)
        ensure_user_active(request.identity_id, self.db)
        return (
            EligibilityCheck(self.db, actor.id)
            .ensure_may_assign_role(
                GlobalRoleAssignmentModel(
                    identity_id=request.identity_id,
                    role_id=request.role_id,
                    requested_on=naive_utc_now(),
                    requested_by_id=actor.id,
                ),
            )
            .add()
        )

    def delete_assignment(self, id_: UUID, *, actor: User) -> GlobalRoleAssignment:
        assignment = (
            EligibilityCheck(self.db, actor.id)
            .ensure_may_change_assignment(id_)
            .delete()
        )
        remove_approved_role(self.db, GlobalAuthAssignment, assignment)
        return assignment

    def update_assignment(
        self, request: UpdateGlobalRoleAssignment, *, actor: User
    ) -> GlobalRoleAssignment:
        granted = EligibilityCheck(self.db, actor.id).ensure_may_change_assignment(
            request.id
        )
        assignment = granted.row
        previous_role_id = assignment.role_id

        if (role_id := request.role_id) is not None:
            self.ensure_is_global_scope(role_id)
            ensure_user_active(assignment.identity_id, self.db)
            assignment.role_id = role_id
        if (decision := request.decision) is not None:
            ensure_can_decide(assignment, decision)
            assignment.decision = decision
            assignment.decided_on = naive_utc_now()
            assignment.decided_by_id = actor.id

        granted.save()
        sync_approved_role(self.db, GlobalAuthAssignment, assignment, previous_role_id)
        return assignment

    def ensure_is_global_scope(self, role_id: UUID) -> None:
        role = self.db.get(RoleModel, role_id)
        if role and role.scope != Scope.GLOBAL:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role not found for this scope",
            )
