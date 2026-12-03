from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authorization.admin.elevations import ADMIN_MAX_ELEVATION, AdminElevations
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.core.logging import logger
from app.events.enums import EventEntityType, EventType
from app.events.schema import CreateEvent
from app.events.service import EventService
from app.shared.model import naive_utc_now
from app.users.model import User


def recover_admin(db: Session, email: str) -> None:
    matches = db.scalars(
        select(User).where(func.lower(User.email) == func.lower(email))
    ).all()
    exact = [match for match in matches if match.email == email]
    if not matches:
        raise LookupError(f"No user with email {email}")
    if len(exact) != 1 and len(matches) > 1:
        raise LookupError(
            f"Several users have email {email} in different capitals; "
            "type it exactly as stored"
        )
    user = exact[0] if exact else matches[0]
    system_account = db.scalar(
        select(User).where(User.external_id == SYSTEM_ACCOUNT_BOT_EXTERNAL_ID)
    )
    if system_account is None:
        raise LookupError("The system account is missing")
    AdminElevations(db).start(user.id, naive_utc_now() + ADMIN_MAX_ELEVATION)
    EventService(db).create_event(
        CreateEvent(
            name=EventType.ADMIN_ACCESS_RECOVERED,
            actor_id=system_account.id,
            subject_id=user.id,
            subject_type=EventEntityType.USER,
        )
    )
    logger.warning(f"{email} is admin for one hour, recovered from the command line")
