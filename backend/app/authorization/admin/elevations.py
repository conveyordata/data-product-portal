from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, Select, event, or_, select
from sqlalchemy.orm import Session, SessionTransaction

from app.authorization.admin.model import AdminElevation
from app.authorization.admin.schema_response import (
    AdminElevationResponse,
    ElevationStatus,
)
from app.shared.model import naive_utc_now, utcnow
from app.users.model import User

_ADMIN_BY_USER = "admin_by_user"
_ELIGIBILITY_GUARDED = "eligibility_guarded"


def user_is_admin_clause(user_id: UUID) -> ColumnElement[bool]:
    return active_elevations(user_id).correlate(None).exists()


class AdminElevations:
    def __init__(self, db: Session) -> None:
        self.db = db

    def is_admin(self, user_id: UUID) -> bool:
        known: dict[UUID, bool] = self.db.info.setdefault(_ADMIN_BY_USER, {})
        if user_id not in known:
            known[user_id] = bool(self.db.scalar(select(user_is_admin_clause(user_id))))
        return known[user_id]

    def current(self, user_id: UUID) -> AdminElevationResponse:
        elevation = self.db.scalars(
            active_elevations(user_id)
            .order_by(AdminElevation.expiry.desc().nulls_first())
            .limit(1)
        ).first()
        if elevation is None:
            return AdminElevationResponse(elevation=ElevationStatus.NONE)
        if elevation.expiry is None:
            return AdminElevationResponse(elevation=ElevationStatus.PERMANENT)
        return AdminElevationResponse(
            elevation=ElevationStatus.TEMPORARY, expiry=elevation.expiry
        )

    def start(self, user_id: UUID, expiry: datetime) -> None:
        self.db.execute(select(User.id).where(User.id == user_id).with_for_update())
        self.revoke(user_id)
        self.db.add(AdminElevation(user_id=user_id, expiry=expiry))
        self.db.flush()

    def revoke(self, user_id: UUID) -> None:
        for elevation in self.db.scalars(
            active_elevations(user_id).where(AdminElevation.expiry.is_not(None))
        ):
            elevation.revoked_at = naive_utc_now()
        self.db.flush()
        self._forget()

    def _forget(self) -> None:
        self.db.info.pop(_ADMIN_BY_USER, None)


def active_elevations(user_id: UUID) -> Select[AdminElevation]:
    return select(AdminElevation).where(
        AdminElevation.user_id == user_id,
        AdminElevation.revoked_at.is_(None),
        or_(AdminElevation.expiry.is_(None), AdminElevation.expiry > utcnow()),
    )


def mark_eligibility_guarded(db: Session) -> None:
    db.info[_ELIGIBILITY_GUARDED] = True


def eligibility_guarded(db: Session) -> bool:
    return bool(db.info.get(_ELIGIBILITY_GUARDED))


@event.listens_for(Session, "after_transaction_end")
def _forget_session_state(session: Session, transaction: SessionTransaction) -> None:
    AdminElevations(session)._forget()
    if transaction.parent is None:
        session.info.pop(_ELIGIBILITY_GUARDED, None)
