from enum import Enum

from sqlalchemy import event
from sqlalchemy.orm import Session, SessionTransaction

_FLAGS = "transaction_flags"


class TransactionFlag(Enum):
    """Markers that last until the outermost transaction ends.

    They let `app.authorization.admin.service` refuse a write to roles, global
    role assignments or group members that a user made without an
    `AdminService.ensure_may_*` check.

    USER_ACTED: a user acted in this transaction (set by `acting_as`).
    ELIGIBILITY_GUARDED: an `AdminService.ensure_may_*` check ran.
    """

    USER_ACTED = "user_acted"
    ELIGIBILITY_GUARDED = "eligibility_guarded"


def mark(db: Session, flag: TransactionFlag) -> None:
    db.info.setdefault(_FLAGS, set()).add(flag)


def is_marked(db: Session, flag: TransactionFlag) -> bool:
    return flag in db.info.get(_FLAGS, ())


@event.listens_for(Session, "after_transaction_end")
def _forget_flags(session: Session, transaction: SessionTransaction) -> None:
    if transaction.parent is None:
        session.info.pop(_FLAGS, None)
