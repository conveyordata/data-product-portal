from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, Select, event, or_, select
from sqlalchemy.orm import Session

from app.authorization.admin.model import AdminElevation
from app.authorization.admin.schema_response import (
    AdminElevationResponse,
    ElevationStatus,
)
from app.shared.model import naive_utc_now, to_naive_utc, utcnow
from app.users.model import User

ADMIN_MAX_ELEVATION = timedelta(hours=1)
_ADMIN_BY_USER = "admin_by_user"


def user_is_admin_clause(user_id: UUID) -> ColumnElement[bool]:
    return _active_elevations(user_id).correlate(None).exists()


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
            _active_elevations(user_id)
            .order_by(AdminElevation.expiry.desc().nulls_first())
            .limit(1)
        ).first()
        if elevation is None:
            return AdminElevationResponse(elevation=ElevationStatus.NONE)
        if elevation.expiry is None:
            return AdminElevationResponse(elevation=ElevationStatus.PERMANENT)
        return AdminElevationResponse(
            elevation=ElevationStatus.TEMPORARY,
            expiry=elevation.expiry.replace(tzinfo=timezone.utc),
        )

    def start(self, user_id: UUID, expiry: datetime) -> None:
        naive_expiry = _ensure_valid_expiry(expiry)
        self.revoke(user_id)
        self.db.add(AdminElevation(user_id=user_id, expiry=naive_expiry))
        self.db.flush()

    def revoke(self, user_id: UUID) -> None:
        self.db.execute(select(User.id).where(User.id == user_id).with_for_update())
        for elevation in self.db.scalars(
            _active_elevations(user_id).where(AdminElevation.expiry.is_not(None))
        ):
            elevation.revoked_at = naive_utc_now()
        self.db.flush()
        _forget_admins(self.db)


def _ensure_valid_expiry(expiry: datetime) -> datetime:
    now = naive_utc_now()
    naive_expiry = to_naive_utc(expiry)
    if naive_expiry <= now:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Admin expiry must be in the future",
        )
    if naive_expiry > now + ADMIN_MAX_ELEVATION:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Admin expiry must be at most 1 hour away",
        )
    return naive_expiry


def _active_elevations(user_id: UUID) -> Select[AdminElevation]:
    return select(AdminElevation).where(
        AdminElevation.user_id == user_id,
        AdminElevation.revoked_at.is_(None),
        or_(AdminElevation.expiry.is_(None), AdminElevation.expiry > utcnow()),
    )


def _forget_admins(db: Session) -> None:
    db.info.pop(_ADMIN_BY_USER, None)


@event.listens_for(Session, "after_transaction_end")
def _forget_admins_after_transaction(session: Session, *_: Any) -> None:
    _forget_admins(session)
