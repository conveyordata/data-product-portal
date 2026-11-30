from typing import Any, Optional
from uuid import UUID

from sqlalchemy import ColumnElement, Select, event, or_, select
from sqlalchemy.orm import Session

from app.authorization.admin.model import AdminElevation
from app.shared.model import utcnow

_ADMIN_BY_USER = "admin_by_user"


def user_is_admin_clause(user_id: UUID) -> ColumnElement[bool]:
    return active_elevations(user_id).correlate(None).exists()


class AdminStatus:
    def __init__(self, db: Session) -> None:
        self.db = db

    def is_admin(self, user_id: UUID) -> bool:
        known: dict[UUID, bool] = self.db.info.setdefault(_ADMIN_BY_USER, {})
        if user_id not in known:
            known[user_id] = bool(self.db.scalar(select(user_is_admin_clause(user_id))))
        return known[user_id]

    def current(self, user_id: UUID) -> Optional[AdminElevation]:
        return self.db.scalars(
            active_elevations(user_id)
            .order_by(AdminElevation.expiry.desc().nulls_first())
            .limit(1)
        ).first()

    def forget(self) -> None:
        self.db.info.pop(_ADMIN_BY_USER, None)


def active_elevations(user_id: UUID) -> Select[AdminElevation]:
    return select(AdminElevation).where(
        AdminElevation.user_id == user_id,
        AdminElevation.revoked_at.is_(None),
        or_(AdminElevation.expiry.is_(None), AdminElevation.expiry > utcnow()),
    )


@event.listens_for(Session, "after_transaction_end")
def _forget_admins(session: Session, *_: Any) -> None:
    AdminStatus(session).forget()
