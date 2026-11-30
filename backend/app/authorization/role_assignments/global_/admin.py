from datetime import datetime, timedelta
from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, Select, event, or_, select
from sqlalchemy.orm import Session

from app.authorization.role_assignments.global_.model import AdminElevation
from app.shared.model import naive_utc_now, to_naive_utc, utcnow
from app.users.model import User

_ADMIN_MAX_ELEVATION = timedelta(hours=1)
_ADMIN_BY_USER = "admin_by_user"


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


def _active_elevations(user_id: UUID) -> Select[AdminElevation]:
    return select(AdminElevation).where(
        AdminElevation.user_id == user_id,
        AdminElevation.revoked_at.is_(None),
        or_(AdminElevation.expiry.is_(None), AdminElevation.expiry > utcnow()),
    )


@event.listens_for(Session, "after_transaction_end")
def _forget_admins(session: Session, *_: Any) -> None:
    session.info.pop(_ADMIN_BY_USER, None)
