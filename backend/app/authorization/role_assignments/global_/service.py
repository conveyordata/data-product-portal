from datetime import datetime
from typing import Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.authorization.casbin_sync import CasbinSync
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.admin import (
    CAN_BECOME_ADMIN_ROLE_ID,
    PLATFORM_ADMINS_GROUP_ID,
    AdminElevationService,
)
from app.authorization.role_assignments.global_.model import (
    GlobalRoleAssignment as GlobalRoleAssignmentModel,
)
from app.authorization.role_assignments.global_.schema import (
    GlobalRoleAssignment,
    RoleAssignmentRequest,
    UpdateGlobalRoleAssignment,
)
from app.authorization.roles.model import Role as RoleModel
from app.authorization.roles.schema import Prototype, Scope
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.core.authz.actions import AuthorizationAction
from app.core.authz.authorization import CasbinPolicies
from app.core.logging import logger
from app.database.database import ensure_exists
from app.events.enums import EventEntityType, EventType
from app.events.schema import CreateEvent
from app.events.service import EventService
from app.groups.model import Group, GroupMembership
from app.shared.model import naive_utc_now
from app.users.model import User as UserModel
from app.users.schema import User

_CAN_BECOME_ADMIN = "Can become admin"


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
        AdminElevationService(self.db).ensure_may_change_eligibility(
            actor.id, role_ids=[request.role_id]
        )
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
        assignment = self.get_assignment(id_)
        AdminElevationService(self.db).ensure_may_change_eligibility(
            actor.id, role_ids=[assignment.role_id]
        )

        self.db.delete(assignment)
        self.db.flush()
        return assignment

    def update_assignment(
        self, request: UpdateGlobalRoleAssignment, *, actor: User
    ) -> GlobalRoleAssignment:
        assignment = self.get_assignment(request.id)
        role_ids = [assignment.role_id]
        if request.role_id is not None:
            role_ids.append(request.role_id)
        AdminElevationService(self.db).ensure_may_change_eligibility(
            actor.id, role_ids=role_ids
        )

        if (role_id := request.role_id) is not None:
            self.ensure_is_global_scope(role_id)
            assignment.role_id = role_id
        if (decision := request.decision) is not None:
            assignment.decision = decision
            assignment.decided_on = naive_utc_now()
            assignment.decided_by_id = actor.id

        self.db.flush()
        return assignment

    def ensure_can_decide(self, id_: UUID, decision: DecisionStatus) -> None:
        original = self.get_assignment(id_)
        if original.decision not in (DecisionStatus.PENDING, decision):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="This assignment was already decided",
            )

    def become_admin(self, user: User, expiry: datetime) -> None:
        if not CasbinPolicies().allows(
            sub=str(user.id),
            dom="*",
            obj="*",
            act=AuthorizationAction.GLOBAL__BECOME_ADMIN,
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is not allowed to elevate to admin",
            )
        AdminElevationService(self.db).elevate(user.id, expiry)

    def grant_eligibility(self, email: str) -> None:
        user = self.db.scalar(select(UserModel).where(UserModel.email == email))
        if user is None:
            raise LookupError(f"No user with email {email}")
        system_account = self.db.scalar(
            select(UserModel).where(
                UserModel.external_id == SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
            )
        )
        if system_account is None:
            raise LookupError("The system account is missing")
        if not AdminElevationService(self.db).grants_eligibility(
            PLATFORM_ADMINS_GROUP_ID
        ):
            self._restore_platform_admins()

        self.db.execute(
            insert(GroupMembership)
            .values(group_id=PLATFORM_ADMINS_GROUP_ID, member_identity_id=user.id)
            .on_conflict_do_nothing()
        )
        EventService(self.db).create_event(
            CreateEvent(
                name=EventType.ADMIN_ELIGIBILITY_GRANTED,
                actor_id=system_account.id,
                subject_id=user.id,
                subject_type=EventEntityType.USER,
                target_id=PLATFORM_ADMINS_GROUP_ID,
                target_type=EventEntityType.IDENTITY,
            )
        )
        self.db.flush()
        CasbinSync(self.db).rebuild()
        logger.warning(f"{email} may now become admin, granted from the command line")

    def _restore_platform_admins(self) -> None:
        if self.db.get(Group, PLATFORM_ADMINS_GROUP_ID) is None:
            self.db.add(
                Group(
                    id=PLATFORM_ADMINS_GROUP_ID,
                    external_id=str(PLATFORM_ADMINS_GROUP_ID),
                    display_name="Platform admins",
                )
            )
        role = self.db.scalar(
            select(RoleModel).where(
                RoleModel.name == _CAN_BECOME_ADMIN, RoleModel.scope == Scope.GLOBAL
            )
        )
        if role is None:
            role = RoleModel(
                id=CAN_BECOME_ADMIN_ROLE_ID,
                name=_CAN_BECOME_ADMIN,
                scope=Scope.GLOBAL,
                prototype=Prototype.CUSTOM,
                description="Lets its holders become admin for at most one hour",
                permissions=[AuthorizationAction.GLOBAL__BECOME_ADMIN],
            )
            self.db.add(role)
        elif AuthorizationAction.GLOBAL__BECOME_ADMIN not in role.permissions:
            role.permissions = [
                *role.permissions,
                AuthorizationAction.GLOBAL__BECOME_ADMIN,
            ]
        self.db.flush()
        assignment = self.db.scalar(
            select(GlobalRoleAssignmentModel).where(
                GlobalRoleAssignmentModel.identity_id == PLATFORM_ADMINS_GROUP_ID
            )
        )
        if assignment is None:
            assignment = GlobalRoleAssignmentModel(identity_id=PLATFORM_ADMINS_GROUP_ID)
            self.db.add(assignment)
        assignment.role_id = role.id
        assignment.decision = DecisionStatus.APPROVED
        assignment.decided_on = naive_utc_now()
        self.db.flush()
        logger.warning(
            "Restored the Platform admins group and its Can become admin role"
        )

    def ensure_is_global_scope(self, role_id: UUID) -> None:
        role = self.db.get(RoleModel, role_id)
        if role and role.scope != Scope.GLOBAL:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role not found for this scope",
            )
