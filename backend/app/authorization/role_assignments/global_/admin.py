from typing import Any, Optional
from uuid import UUID

from sqlalchemy import ColumnElement, Select, event, or_, select
from sqlalchemy.orm import Session

from app.authorization.role_assignments.global_.model import AdminElevation
from app.shared.model import utcnow

_ADMIN_BY_USER = "admin_by_user"


def active_elevations(user_id: UUID) -> Select[AdminElevation]:
    return select(AdminElevation).where(
        AdminElevation.user_id == user_id,
        AdminElevation.revoked_at.is_(None),
        or_(AdminElevation.until.is_(None), AdminElevation.until > utcnow()),
    )


def user_is_admin_clause(user_id: UUID) -> ColumnElement[bool]:
    return active_elevations(user_id).correlate(None).exists()


def is_admin(db: Session, user_id: UUID) -> bool:
    known: dict[UUID, bool] = db.info.setdefault(_ADMIN_BY_USER, {})
    if user_id not in known:
        known[user_id] = bool(db.scalar(select(user_is_admin_clause(user_id))))
    return known[user_id]


def current_elevation(db: Session, user_id: UUID) -> Optional[AdminElevation]:
    return db.scalars(
        active_elevations(user_id)
        .order_by(AdminElevation.until.desc().nulls_first())
        .limit(1)
    ).first()


@event.listens_for(Session, "after_flush")
def _forget_admins_when_elevations_change(session: Session, _: Any) -> None:
    changed = (*session.new, *session.dirty, *session.deleted)
    if any(isinstance(row, AdminElevation) for row in changed):
        session.info.pop(_ADMIN_BY_USER, None)


@event.listens_for(Session, "after_transaction_end")
def _forget_admins_when_transaction_ends(session: Session, _: Any) -> None:
    session.info.pop(_ADMIN_BY_USER, None)
