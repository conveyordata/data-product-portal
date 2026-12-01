import copy
from datetime import datetime, timedelta, timezone
from typing import Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import asc, func, or_, select
from sqlalchemy.orm import Session, contains_eager

from app.authorization.role_assignments.data_product.auth import (
    DataProductAuthAssignment,
)
from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment as DataProductRoleAssignmentModel,
)
from app.authorization.role_assignments.data_product.schema import (
    DataProductRoleAssignment,
    UpdateDataProductRoleAssignment,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Prototype, Scope
from app.core.authz import Action
from app.data_products.model import ensure_data_product_exists
from app.data_products.status import AbstractDataProductStatus
from app.database.database import ensure_exists
from app.groups.model import GroupMembership
from app.groups.service import GroupService
from app.identities.model import ensure_identity_exists
from app.identities.type import IdentityType
from app.shared.model import naive_utc_now
from app.users.model import User as UserModel
from app.users.schema import User
from app.users.schema_response import (
    DataProductRoleAssignmentRequest,
)


class RoleAssignmentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_assignment(self, id_: UUID) -> DataProductRoleAssignment:
        return ensure_exists(id_, self.db, DataProductRoleAssignmentModel)

    def list_assignments(
        self,
        *,
        data_product_id: Optional[UUID] = None,
        identity_id: Optional[UUID] = None,
        role_id: Optional[UUID] = None,
        decision: Optional[DecisionStatus] = None,
    ) -> Sequence[DataProductRoleAssignment]:
        """
        Lists assignments for a given data product, identity, or role.
        Joins to exclude assignments whose data product is hidden from the current user,
        so the Pydantic validation doesn't fail down the line.
        Uses `contains_eager` to avoid a 2nd query caused by lazy loading that will be executed anyway.
        """
        query = (
            select(DataProductRoleAssignmentModel)
            .join(DataProductRoleAssignmentModel.data_product)
            .options(contains_eager(DataProductRoleAssignmentModel.data_product))
        )

        if data_product_id is not None:
            query = query.where(
                DataProductRoleAssignmentModel.data_product_id == data_product_id
            )
        if identity_id is not None:
            query = query.where(
                DataProductRoleAssignmentModel.identity_id == identity_id
            )
        if role_id is not None:
            query = query.where(DataProductRoleAssignmentModel.role_id == role_id)
        if decision is not None:
            query = query.where(DataProductRoleAssignmentModel.decision == decision)

        return self.db.scalars(query).all()

    def create_assignment(
        self, data_product_id: UUID, role_id: UUID, identity_id: UUID, *, actor: User
    ) -> DataProductRoleAssignment:
        self.ensure_is_data_product_scope(role_id)
        self._ensure_owner_is_user(role_id, identity_id)
        dp = ensure_data_product_exists(data_product_id, self.db)
        if dp.status == AbstractDataProductStatus.DELETING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Data product '{dp.name}' is pending deletion and cannot be modified",
            )
        existing_assignment = self.db.scalar(
            select(DataProductRoleAssignmentModel).where(
                DataProductRoleAssignmentModel.identity_id == identity_id,
                DataProductRoleAssignmentModel.data_product_id == data_product_id,
            )
        )
        if existing_assignment:
            if existing_assignment.decision == DecisionStatus.DENIED:
                self.db.delete(existing_assignment)
                self.db.flush()
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Role assignment already exists for this identity and data product."
                    ),
                )

        role_assignment = DataProductRoleAssignmentModel(
            identity_id=identity_id,
            role_id=role_id,
            data_product_id=data_product_id,
            requested_on=naive_utc_now(),
            requested_by_id=actor.id,
        )
        self.db.add(role_assignment)
        self.db.flush()
        return role_assignment

    def delete_assignment(self, id_: UUID) -> DataProductRoleAssignment:
        assignment = self.get_assignment(id_)
        self._guard_against_illegal_owner_removal(assignment)

        result = copy.deepcopy(assignment)
        self.db.delete(assignment)
        self.db.flush()
        if result.decision == DecisionStatus.APPROVED:
            DataProductAuthAssignment(result).remove()
        return result

    def update_assignment(
        self, request: UpdateDataProductRoleAssignment, *, actor: User
    ) -> DataProductRoleAssignment:
        self.db.execute(
            select(DataProductRoleAssignmentModel.id)
            .where(DataProductRoleAssignmentModel.id == request.id)
            .with_for_update()
        )
        assignment = ensure_exists(
            request.id, self.db, DataProductRoleAssignmentModel, populate_existing=True
        )
        if request.decision is not None:
            self._ensure_can_decide(assignment, request.decision)
        self._guard_against_illegal_owner_removal(assignment)
        previous_role_id = assignment.role_id

        target_role_id = request.role_id or assignment.role_id
        if target_role_id is not None and (
            request.role_id is not None or request.decision == DecisionStatus.APPROVED
        ):
            self._ensure_owner_is_user(target_role_id, assignment.identity_id)

        if (role_id := request.role_id) is not None:
            self.ensure_is_data_product_scope(role_id)
            assignment.role_id = role_id
        if (decision := request.decision) is not None:
            assignment.decision = decision
            assignment.decided_on = naive_utc_now()
            assignment.decided_by_id = actor.id

        self.db.flush()
        self.db.refresh(assignment)
        if assignment.decision == DecisionStatus.APPROVED:
            if assignment.role_id == previous_role_id:
                DataProductAuthAssignment(assignment).add()
            else:
                DataProductAuthAssignment(
                    assignment, previous_role_id=previous_role_id
                ).swap()
        return assignment

    def ensure_is_data_product_scope(self, role_id: UUID) -> None:
        role = self.db.get(Role, role_id)
        if role and role.scope != Scope.DATA_PRODUCT:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role not found for this scope",
            )

    def ensure_owners_are_users(self, identity_ids: Sequence[UUID]) -> None:
        for identity_id in identity_ids:
            if ensure_identity_exists(identity_id, self.db).type != IdentityType.USER:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Only users can be Data Product owners",
                )

    def _ensure_owner_is_user(self, role_id: UUID, identity_id: UUID) -> None:
        role = self.db.get(Role, role_id)
        if role is not None and role.prototype == Prototype.OWNER:
            self.ensure_owners_are_users([identity_id])

    def _guard_against_illegal_owner_removal(
        self, assignment: DataProductRoleAssignment
    ) -> None:
        if (
            assignment.role is not None
            and assignment.role.prototype == Prototype.OWNER
            and assignment.decision == DecisionStatus.APPROVED
            and self._count_owners(assignment.data_product_id) <= 1
        ):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "A data product must always be owned by at least one user",
            )

    def _count_owners(self, data_product_id: UUID) -> int:
        query = (
            select(func.count())
            .select_from(DataProductRoleAssignmentModel)
            .where(
                DataProductRoleAssignmentModel.data_product_id == data_product_id,
                DataProductRoleAssignmentModel.decision == DecisionStatus.APPROVED,
            )
            .join(Role)
            .where(Role.prototype == Prototype.OWNER)
        )
        return self.db.scalar(query)

    def get_user_requests(
        self,
        user: User,
        hide_old_inactive: bool,
    ) -> Sequence[DataProductRoleAssignmentRequest]:
        query = (
            select(DataProductRoleAssignmentModel)
            .join(DataProductRoleAssignmentModel.data_product)
            .options(contains_eager(DataProductRoleAssignmentModel.data_product))
            .filter(
                or_(
                    DataProductRoleAssignmentModel.identity_id == user.id,
                    DataProductRoleAssignmentModel.requested_by_id == user.id,
                ),
            )
            .order_by(asc(DataProductRoleAssignmentModel.requested_on))
        )
        if hide_old_inactive:
            thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
            query = query.where(
                or_(
                    DataProductRoleAssignmentModel.decision == DecisionStatus.PENDING,
                    DataProductRoleAssignmentModel.requested_on >= thirty_days_ago,
                )
            )
        actions = self.db.scalars(query).unique().all()
        return [
            DataProductRoleAssignmentRequest.model_validate(action)
            for action in actions
        ]

    def get_pending_data_product_role_assignments(
        self, user: User
    ) -> Sequence[DataProductRoleAssignmentRequest]:
        user_group_ids = GroupService(self.db).get_groups_ids_identity_is_member_of(
            user.id
        )

        data_product_ids = (
            select(DataProductRoleAssignmentModel.data_product_id)
            .join(Role, DataProductRoleAssignmentModel.role_id == Role.id)
            .where(
                or_(
                    DataProductRoleAssignmentModel.identity_id == user.id,
                    DataProductRoleAssignmentModel.identity_id.in_(user_group_ids),
                ),
                DataProductRoleAssignmentModel.decision == DecisionStatus.APPROVED,
                Role.permissions.contains(
                    [Action.DATA_PRODUCT__APPROVE_USER_REQUEST.value]
                ),
            )
            .scalar_subquery()
        )

        actions = (
            self.db.scalars(
                select(DataProductRoleAssignmentModel)
                .filter(
                    DataProductRoleAssignmentModel.decision == DecisionStatus.PENDING
                )
                .filter(
                    DataProductRoleAssignmentModel.data_product_id.in_(data_product_ids)
                )
                .order_by(asc(DataProductRoleAssignmentModel.requested_on))
            )
            .unique()
            .all()
        )
        return [
            DataProductRoleAssignmentRequest.model_validate(action)
            for action in actions
        ]

    def users_with_authz_action(
        self, data_product_id: UUID, action: Action
    ) -> Sequence[User]:
        direct_user_ids = (
            select(UserModel.id)
            .join(
                DataProductRoleAssignmentModel,
                DataProductRoleAssignmentModel.identity_id == UserModel.id,
            )
            .join(
                Role,
                DataProductRoleAssignmentModel.role_id == Role.id,
            )
            .where(
                DataProductRoleAssignmentModel.data_product_id == data_product_id,
                DataProductRoleAssignmentModel.decision == DecisionStatus.APPROVED,
                Role.permissions.contains([action]),
            )
        )

        group_member_user_ids = (
            select(UserModel.id)
            .join(
                GroupMembership,
                GroupMembership.member_identity_id == UserModel.id,
            )
            .join(
                DataProductRoleAssignmentModel,
                DataProductRoleAssignmentModel.identity_id == GroupMembership.group_id,
            )
            .join(
                Role,
                DataProductRoleAssignmentModel.role_id == Role.id,
            )
            .where(
                DataProductRoleAssignmentModel.data_product_id == data_product_id,
                DataProductRoleAssignmentModel.decision == DecisionStatus.APPROVED,
                Role.permissions.contains([action]),
            )
        )

        authorized_user_ids = direct_user_ids.union(group_member_user_ids)

        return (
            self.db.scalars(
                select(UserModel).where(UserModel.id.in_(authorized_user_ids))
            )
            .unique()
            .all()
        )

    def _ensure_can_decide(
        self, original: DataProductRoleAssignmentModel, decision: DecisionStatus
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
