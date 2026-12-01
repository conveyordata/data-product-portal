from typing import Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.admin.service import AdminService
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
from app.database.database import ensure_exists
from app.shared.model import naive_utc_now
from app.users.schema import User


class RoleAssignmentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_assignment(self, id_: UUID) -> GlobalRoleAssignment:
        return ensure_exists(id_, self.db, GlobalRoleAssignmentModel)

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
        AdminService(self.db).ensure_may_grant_role(actor.id, role_id=request.role_id)
        role_assignment = GlobalRoleAssignmentModel(
            identity_id=request.identity_id,
            role_id=request.role_id,
            requested_on=naive_utc_now(),
            requested_by_id=actor.id,
        )
        self.db.add(role_assignment)
        self.db.flush()
        return role_assignment

    def delete_assignment(self, id_: UUID, *, actor: User) -> GlobalRoleAssignment:
        assignment = AdminService(self.db).ensure_may_change_assignment(actor.id, id_)

        self.db.delete(assignment)
        self.db.flush()
        if assignment.decision == DecisionStatus.APPROVED:
            GlobalAuthAssignment(assignment).remove()
        return assignment

    def update_assignment(
        self, request: UpdateGlobalRoleAssignment, *, actor: User
    ) -> GlobalRoleAssignment:
        assignment = AdminService(self.db).ensure_may_change_assignment(
            actor.id, request.id, new_role_id=request.role_id
        )
        previous_role_id = assignment.role_id

        if (role_id := request.role_id) is not None:
            self.ensure_is_global_scope(role_id)
            assignment.role_id = role_id
        if (decision := request.decision) is not None:
            self._ensure_undecided(assignment, decision)
            assignment.decision = decision
            assignment.decided_on = naive_utc_now()
            assignment.decided_by_id = actor.id

        self.db.flush()
        if assignment.decision == DecisionStatus.APPROVED:
            if assignment.role_id == previous_role_id:
                GlobalAuthAssignment(assignment).add()
            else:
                GlobalAuthAssignment(
                    assignment, previous_role_id=previous_role_id
                ).swap()
        return assignment

    def ensure_can_decide(self, id_: UUID, decision: DecisionStatus) -> None:
        self._ensure_undecided(self.get_assignment(id_), decision)

    def ensure_is_global_scope(self, role_id: UUID) -> None:
        role = self.db.get(RoleModel, role_id)
        if role and role.scope != Scope.GLOBAL:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role not found for this scope",
            )

    def _ensure_undecided(
        self, assignment: GlobalRoleAssignment, decision: DecisionStatus
    ) -> None:
        if assignment.decision not in (DecisionStatus.PENDING, decision):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="This assignment was already decided",
            )
