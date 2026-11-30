from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Iterable, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, Select, event, exists, func, or_, select
from sqlalchemy.orm import Session

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import (
    AdminElevation,
    GlobalRoleAssignment,
)
from app.shared.model import naive_utc_now, to_naive_utc, utcnow
from app.users.model import User

if TYPE_CHECKING:
    from app.core.authz.actions import AuthorizationAction

PLATFORM_ADMINS_GROUP_ID = UUID("b04dc5cb-2859-4d84-b95b-5254f21b5d35")
CAN_BECOME_ADMIN_ROLE_ID = UUID("0d1b70da-54a1-4bba-9008-2a843c5e68cf")
_ADMIN_MAX_ELEVATION = timedelta(hours=1)
_ADMIN_BY_USER = "admin_by_user"
_ELIGIBILITY_LOCK = "admin_eligibility"


def user_is_admin_clause(user_id: UUID) -> ColumnElement[bool]:
    return _active_elevations(user_id).correlate(None).exists()


class AdminElevationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def is_admin(self, user_id: UUID) -> bool:
        known: dict[UUID, bool] = self.db.info.setdefault(_ADMIN_BY_USER, {})
        if user_id not in known:
            known[user_id] = bool(self.db.scalar(select(user_is_admin_clause(user_id))))
        return known[user_id]

    def current(self, user_id: UUID) -> Optional[AdminElevation]:
        return self.db.scalars(
            _active_elevations(user_id)
            .order_by(AdminElevation.expiry.desc().nulls_first())
            .limit(1)
        ).first()

    def elevate(self, user_id: UUID, expiry: datetime) -> None:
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

    def revoke(self, user_id: UUID) -> None:
        for elevation in self.db.scalars(
            _active_elevations(user_id).where(AdminElevation.expiry.is_not(None))
        ):
            elevation.revoked_at = naive_utc_now()
        self.db.flush()
        _forget_admins(self.db)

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
        if self.is_admin(actor_id):
            return
        privileged = self._privileged_role_ids()
        if (
            _become_admin() in permissions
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

    def grants_eligibility(self, identity_id: UUID) -> bool:
        return self._holds_any_role(
            [identity_id], self._privileged_role_ids(), (DecisionStatus.APPROVED,)
        )

    def _privileged_role_ids(self) -> set[UUID]:
        from app.authorization.roles.model import Role

        return set(
            self.db.scalars(
                select(Role.id).where(Role.permissions.contains([_become_admin()]))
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


def _become_admin() -> "AuthorizationAction":
    from app.core.authz.actions import AuthorizationAction

    return AuthorizationAction.GLOBAL__BECOME_ADMIN


def _active_elevations(user_id: UUID) -> Select[AdminElevation]:
    return select(AdminElevation).where(
        AdminElevation.user_id == user_id,
        AdminElevation.revoked_at.is_(None),
        or_(AdminElevation.expiry.is_(None), AdminElevation.expiry > utcnow()),
    )


@event.listens_for(Session, "after_transaction_end")
def _forget_admins(session: Session, *_: Any) -> None:
    session.info.pop(_ADMIN_BY_USER, None)
