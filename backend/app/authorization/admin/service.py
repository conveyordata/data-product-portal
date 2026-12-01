from datetime import datetime, timedelta
from typing import Any, Iterable
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import event, exists, func, select
from sqlalchemy.orm import ORMExecuteState, Session, SessionTransaction

from app.authorization.admin.elevations import (
    AdminElevations,
    user_is_admin_clause,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.roles.model import Role
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.core.authz.actions import AuthorizationAction
from app.core.authz.authorization import CasbinPolicies
from app.core.logging import logger
from app.database.database import ensure_exists
from app.database.visibility import user_acted_in_transaction
from app.events.enums import EventEntityType, EventType
from app.events.schema import CreateEvent
from app.events.service import EventService
from app.groups.model import GroupMembership
from app.shared.model import naive_utc_now, to_naive_utc
from app.users.model import User

_ADMIN_MAX_ELEVATION = timedelta(hours=1)
_ELIGIBILITY_LOCK = "admin_eligibility"
_ELIGIBILITY_GUARDED = "eligibility_guarded"
_GUARDED_MODELS = (Role, GlobalRoleAssignment, GroupMembership)
_GUARDED_TABLES = {model.__tablename__ for model in _GUARDED_MODELS}


class EligibilityGuardSkipped(RuntimeError):
    pass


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

    def ensure_may_change_role(
        self,
        actor_id: UUID,
        *,
        role_id: UUID | None = None,
        permissions: Iterable[int] = (),
    ) -> None:
        self._lock()
        self._ensure_may_change(
            actor_id,
            role_ids=[role_id] if role_id else (),
            permissions=permissions,
        )

    def ensure_may_assign_role(self, actor_id: UUID, role_id: UUID) -> None:
        self._lock()
        self._ensure_may_change(actor_id, role_ids=[role_id])

    def ensure_may_change_assignment(
        self, actor_id: UUID, assignment_id: UUID, *, new_role_id: UUID | None = None
    ) -> GlobalRoleAssignment:
        self._lock()
        assignment = ensure_exists(
            assignment_id, self.db, GlobalRoleAssignment, populate_existing=True
        )
        role_ids = [assignment.role_id]
        if new_role_id is not None:
            role_ids.append(new_role_id)
        self._ensure_may_change(actor_id, role_ids=role_ids)
        return assignment

    def ensure_may_change_groups(
        self, actor_id: UUID, group_ids: Iterable[UUID]
    ) -> None:
        self._lock()
        self._ensure_may_change(actor_id, group_ids=group_ids)

    def recover_admin(self, email: str) -> None:
        user = self.db.scalar(select(User).where(User.email == email))
        if user is None:
            raise LookupError(f"No user with email {email}")
        system_account = self.db.scalar(
            select(User).where(User.external_id == SYSTEM_ACCOUNT_BOT_EXTERNAL_ID)
        )
        if system_account is None:
            raise LookupError("The system account is missing")
        AdminElevations(self.db).start(user.id, naive_utc_now() + _ADMIN_MAX_ELEVATION)
        EventService(self.db).create_event(
            CreateEvent(
                name=EventType.ADMIN_ACCESS_RECOVERED,
                actor_id=system_account.id,
                subject_id=user.id,
                subject_type=EventEntityType.USER,
            )
        )
        logger.warning(
            f"{email} is admin for one hour, recovered from the command line"
        )

    def _lock(self) -> None:
        self.db.execute(
            select(func.pg_advisory_xact_lock(func.hashtext(_ELIGIBILITY_LOCK)))
        )
        self.db.info[_ELIGIBILITY_GUARDED] = True

    def _ensure_may_change(
        self,
        actor_id: UUID,
        *,
        role_ids: Iterable[UUID] = (),
        group_ids: Iterable[UUID] = (),
        permissions: Iterable[int] = (),
    ) -> None:
        if self.db.scalar(select(user_is_admin_clause(actor_id))):
            return
        privileged = self._privileged_role_ids()
        if (
            AuthorizationAction.GLOBAL__BECOME_ADMIN in permissions
            or not privileged.isdisjoint(role_ids)
            or self._holds_any_role(list(group_ids), privileged)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an admin can change who may become admin",
            )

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
        AdminElevations(self.db).start(user_id, naive_expiry)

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

    def _holds_any_role(self, identity_ids: list[UUID], role_ids: set[UUID]) -> bool:
        return bool(identity_ids and role_ids) and bool(
            self.db.scalar(
                select(
                    exists().where(
                        GlobalRoleAssignment.identity_id.in_(identity_ids),
                        GlobalRoleAssignment.role_id.in_(role_ids),
                        GlobalRoleAssignment.decision.in_(
                            (DecisionStatus.APPROVED, DecisionStatus.PENDING)
                        ),
                    )
                )
            )
        )


@event.listens_for(Session, "before_flush")
def _require_guard_for_flush(session: Session, *_: Any) -> None:
    if any(isinstance(obj, _GUARDED_MODELS) for obj in session.new) or any(
        isinstance(obj, _GUARDED_MODELS) and session.is_modified(obj)
        for obj in session.dirty
    ):
        _require_guard(session)


@event.listens_for(Session, "do_orm_execute")
def _require_guard_for_statement(state: ORMExecuteState) -> None:
    table = getattr(state.statement, "table", None)
    if (state.is_insert or state.is_update) and (
        getattr(table, "name", None) in _GUARDED_TABLES
    ):
        _require_guard(state.session)


@event.listens_for(Session, "after_transaction_end")
def _forget_guard(session: Session, transaction: SessionTransaction) -> None:
    if transaction.parent is None:
        session.info.pop(_ELIGIBILITY_GUARDED, None)


def _require_guard(session: Session) -> None:
    if user_acted_in_transaction(session) and not session.info.get(
        _ELIGIBILITY_GUARDED
    ):
        raise EligibilityGuardSkipped(
            "Call an AdminService guard before changing roles, global role "
            "assignments or group members"
        )
