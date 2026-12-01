import copy
from typing import Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.output_port.auth import DatasetAuthAssignment
from app.authorization.role_assignments.output_port.model import (
    DatasetRoleAssignment as DatasetRoleAssignmentModel,
)
from app.authorization.role_assignments.output_port.schema import (
    RoleAssignmentOld,
    UpdateOutputPortRoleAssignment,
)
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Prototype, Scope
from app.core.authz import Action
from app.data_products.output_ports.model import ensure_output_port_exists
from app.data_products.status import AbstractDataProductStatus
from app.database.database import ensure_exists
from app.shared.model import naive_utc_now
from app.users.model import User as UserModel
from app.users.schema import User


class RoleAssignmentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_assignment(self, id_: UUID) -> DatasetRoleAssignmentModel:
        return ensure_exists(id_, self.db, DatasetRoleAssignmentModel)

    def list_assignments(
        self,
        *,
        dataset_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        role_id: Optional[UUID] = None,
        decision: Optional[DecisionStatus] = None,
    ) -> Sequence[RoleAssignmentOld]:
        query = select(DatasetRoleAssignmentModel)
        if dataset_id is not None:
            query = query.where(DatasetRoleAssignmentModel.output_port_id == dataset_id)
        if user_id is not None:
            query = query.where(DatasetRoleAssignmentModel.user_id == user_id)
        if role_id is not None:
            query = query.where(DatasetRoleAssignmentModel.role_id == role_id)
        if decision is not None:
            query = query.where(DatasetRoleAssignmentModel.decision == decision)

        return self.db.scalars(query).all()

    def create_assignment(
        self, dataset_id: UUID, role_id: UUID, user_id: UUID, *, actor: User
    ) -> RoleAssignmentOld:
        self.ensure_is_dataset_scope(role_id)
        output_port = ensure_output_port_exists(
            dataset_id,
            self.db,
        )
        if output_port.data_product.status == AbstractDataProductStatus.DELETING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Data product '{output_port.data_product.name}' is pending deletion and cannot be modified",
            )
        existing_assignment = self.db.scalar(
            select(DatasetRoleAssignmentModel).where(
                DatasetRoleAssignmentModel.user_id == user_id,
                DatasetRoleAssignmentModel.output_port_id == dataset_id,
            )
        )
        if existing_assignment:
            if existing_assignment.decision == DecisionStatus.DENIED:
                self.db.delete(existing_assignment)
                self.db.flush()
            else:
                detail = "Role assignment already exists for this user and dataset."
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=detail,
                )

        role_assignment = DatasetRoleAssignmentModel(
            role_id=role_id,
            user_id=user_id,
            output_port_id=dataset_id,
            data_product_id=output_port.data_product_id,
            requested_on=naive_utc_now(),
            requested_by_id=actor.id,
        )
        self.db.add(role_assignment)
        self.db.flush()
        return role_assignment

    def delete_assignment(self, id_: UUID) -> RoleAssignmentOld:
        assignment = self.get_assignment(id_)
        self._guard_against_illegal_owner_removal(assignment)

        result = copy.deepcopy(assignment)
        self.db.delete(assignment)
        self.db.flush()
        if result.decision == DecisionStatus.APPROVED:
            DatasetAuthAssignment(result).remove()
        return result

    def update_assignment(
        self, request: UpdateOutputPortRoleAssignment, *, actor: User
    ) -> DatasetRoleAssignmentModel:
        self.db.execute(
            select(DatasetRoleAssignmentModel.id)
            .where(DatasetRoleAssignmentModel.id == request.id)
            .with_for_update()
        )
        assignment = ensure_exists(
            request.id, self.db, DatasetRoleAssignmentModel, populate_existing=True
        )
        if request.decision is not None:
            self._ensure_can_decide(assignment, request.decision)
        self._guard_against_illegal_owner_removal(assignment)
        previous_role_id = assignment.role_id

        if (role_id := request.role_id) is not None:
            self.ensure_is_dataset_scope(role_id)
            assignment.role_id = role_id
        if (decision := request.decision) is not None:
            assignment.decision = decision
            assignment.decided_on = naive_utc_now()
            assignment.decided_by_id = actor.id

        self.db.flush()
        self.db.refresh(assignment)
        if assignment.decision == DecisionStatus.APPROVED:
            if assignment.role_id == previous_role_id:
                DatasetAuthAssignment(assignment).add()
            else:
                DatasetAuthAssignment(
                    assignment, previous_role_id=previous_role_id
                ).swap()
        return assignment

    def _guard_against_illegal_owner_removal(
        self, assignment: RoleAssignmentOld
    ) -> None:
        if (
            assignment.role is not None
            and assignment.role.prototype == Prototype.OWNER
            and assignment.decision == DecisionStatus.APPROVED
            and self._count_owners(assignment.output_port_id) <= 1
        ):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "A dataset must always be owned by at least one user",
            )

    def _count_owners(self, dataset_id: UUID) -> int:
        query = (
            select(func.count())
            .select_from(DatasetRoleAssignmentModel)
            .where(
                DatasetRoleAssignmentModel.output_port_id == dataset_id,
                DatasetRoleAssignmentModel.decision == DecisionStatus.APPROVED,
            )
            .join(Role)
            .where(Role.prototype == Prototype.OWNER)
        )
        return self.db.scalar(query)

    def ensure_is_dataset_scope(self, role_id: UUID):
        role = self.db.get(Role, role_id)
        if not role:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Role not found",
            )
        if role.scope != Scope.DATASET:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role not found for this scope",
            )

    def has_assignment(self, dataset_id: UUID, user: User) -> bool:
        assignments = self.list_assignments(
            dataset_id=dataset_id,
            user_id=user.id,
            decision=DecisionStatus.APPROVED,
        )
        return len(assignments) > 0

    def users_with_authz_action(
        self, dataset_id: UUID, action: Action
    ) -> Sequence[User]:
        return (
            self.db.scalars(
                select(UserModel)
                .join(
                    DatasetRoleAssignmentModel,
                    DatasetRoleAssignmentModel.user_id == UserModel.id,
                )
                .join(Role, DatasetRoleAssignmentModel.role_id == Role.id)
                .where(
                    DatasetRoleAssignmentModel.output_port_id == dataset_id,
                    DatasetRoleAssignmentModel.decision == DecisionStatus.APPROVED,
                    Role.permissions.contains([action]),
                )
            )
            .unique()
            .all()
        )

    def _ensure_can_decide(
        self, original: DatasetRoleAssignmentModel, decision: DecisionStatus
    ) -> None:
        if original.decision not in (DecisionStatus.PENDING, decision):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="This assignment was already decided",
            )
        if decision == DecisionStatus.APPROVED and original.role_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Cannot approve a request that does not have a role assignment",
            )
