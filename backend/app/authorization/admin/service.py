from datetime import datetime, timedelta
from typing import Iterable
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.authorization.admin.model import AdminElevation
from app.authorization.admin.status import AdminStatus, active_elevations
from app.authorization.casbin_sync import CasbinSync
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Prototype, Scope
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.core.authz.actions import AuthorizationAction
from app.core.authz.authorization import CasbinPolicies
from app.core.logging import logger
from app.events.enums import EventEntityType, EventType
from app.events.schema import CreateEvent
from app.events.service import EventService
from app.groups.model import Group, GroupMembership
from app.shared.model import naive_utc_now, to_naive_utc
from app.users.model import User

PLATFORM_ADMINS_EXTERNAL_ID = "portal-platform-admins"
_CAN_BECOME_ADMIN = "Can become admin"
_ADMIN_MAX_ELEVATION = timedelta(hours=1)
_ELIGIBILITY_LOCK = "admin_eligibility"


class AdminService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def become_admin(self, user_id: UUID, expiry: datetime) -> None:
        if not CasbinPolicies().allows(
            sub=str(user_id),
            dom="*",
            obj="*",
            act=AuthorizationAction.GLOBAL__BECOME_ADMIN,
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is not allowed to elevate to admin",
            )
        self._elevate(user_id, expiry)

    def revoke(self, user_id: UUID) -> None:
        for elevation in self.db.scalars(
            active_elevations(user_id).where(AdminElevation.expiry.is_not(None))
        ):
            elevation.revoked_at = naive_utc_now()
        self.db.flush()
        AdminStatus(self.db).forget()

    def ensure_may_change_eligibility(
        self,
        actor_id: UUID,
        *,
        role_ids: Iterable[UUID] = (),
        group_ids: Iterable[UUID] = (),
        permissions: Iterable[int] = (),
    ) -> None:
        self.db.execute(
            select(func.pg_advisory_xact_lock(func.hashtext(_ELIGIBILITY_LOCK)))
        )
        if AdminStatus(self.db).is_admin(actor_id):
            return
        privileged = self._privileged_role_ids()
        if (
            AuthorizationAction.GLOBAL__BECOME_ADMIN in permissions
            or not privileged.isdisjoint(role_ids)
            or self._holds_any_role(
                list(group_ids),
                privileged,
                (DecisionStatus.APPROVED, DecisionStatus.PENDING),
            )
        ):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Only an admin can change who may become admin",
            )

    def grant_eligibility(self, email: str) -> None:
        user = self.db.scalar(select(User).where(User.email == email))
        if user is None:
            raise LookupError(f"No user with email {email}")
        system_account = self.db.scalar(
            select(User).where(User.external_id == SYSTEM_ACCOUNT_BOT_EXTERNAL_ID)
        )
        if system_account is None:
            raise LookupError("The system account is missing")
        group = self.db.scalar(
            select(Group).where(Group.external_id == PLATFORM_ADMINS_EXTERNAL_ID)
        )
        if group is None or not self._grants_eligibility(group.id):
            group = self._restore_platform_admins(group)

        self.db.execute(
            insert(GroupMembership)
            .values(group_id=group.id, member_identity_id=user.id)
            .on_conflict_do_nothing()
        )
        EventService(self.db).create_event(
            CreateEvent(
                name=EventType.ADMIN_ELIGIBILITY_GRANTED,
                actor_id=system_account.id,
                subject_id=user.id,
                subject_type=EventEntityType.USER,
                target_id=group.id,
                target_type=EventEntityType.IDENTITY,
            )
        )
        self.db.flush()
        CasbinSync(self.db).rebuild()
        logger.warning(f"{email} may now become admin, granted from the command line")

    def _elevate(self, user_id: UUID, expiry: datetime) -> None:
        now = naive_utc_now()
        naive_expiry = to_naive_utc(expiry)
        if naive_expiry <= now:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Admin expiry must be in the future",
            )
        if naive_expiry > now + _ADMIN_MAX_ELEVATION:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Admin expiry must be at most 1 hour away",
            )
        self.db.execute(select(User.id).where(User.id == user_id).with_for_update())
        self.revoke(user_id)
        self.db.add(AdminElevation(user_id=user_id, expiry=expiry))
        self.db.flush()

    def _restore_platform_admins(self, group: Group | None) -> Group:
        if group is None:
            group = Group(
                external_id=PLATFORM_ADMINS_EXTERNAL_ID, display_name="Platform admins"
            )
            self.db.add(group)
        role = self.db.scalar(
            select(Role).where(
                Role.name == _CAN_BECOME_ADMIN, Role.scope == Scope.GLOBAL
            )
        )
        if role is None:
            role = Role(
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
            select(GlobalRoleAssignment).where(
                GlobalRoleAssignment.identity_id == group.id
            )
        )
        if assignment is None:
            assignment = GlobalRoleAssignment(identity_id=group.id)
            self.db.add(assignment)
        assignment.role_id = role.id
        assignment.decision = DecisionStatus.APPROVED
        assignment.decided_on = naive_utc_now()
        self.db.flush()
        logger.warning(
            "Restored the Platform admins group and its Can become admin role"
        )
        return group

    def _grants_eligibility(self, identity_id: UUID) -> bool:
        return self._holds_any_role(
            [identity_id], self._privileged_role_ids(), (DecisionStatus.APPROVED,)
        )

    def _privileged_role_ids(self) -> set[UUID]:
        return set(
            self.db.scalars(
                select(Role.id).where(
                    Role.permissions.contains(
                        [AuthorizationAction.GLOBAL__BECOME_ADMIN]
                    )
                )
            )
        )

    def _holds_any_role(
        self,
        identity_ids: list[UUID],
        role_ids: set[UUID],
        decisions: tuple[DecisionStatus, ...],
    ) -> bool:
        return bool(identity_ids and role_ids) and bool(
            self.db.scalar(
                select(
                    exists().where(
                        GlobalRoleAssignment.identity_id.in_(identity_ids),
                        GlobalRoleAssignment.role_id.in_(role_ids),
                        GlobalRoleAssignment.decision.in_(decisions),
                    )
                )
            )
        )
