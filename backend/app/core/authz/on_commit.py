from typing import Any, Callable

from sqlalchemy import event
from sqlalchemy.orm import Session, SessionTransaction

from app.core.logging import logger

_PENDING = "casbin_on_commit"


def on_commit(db: Session, change: Callable[[], object]) -> None:
    if not db.in_transaction():
        db.begin()
    db.info.setdefault(_PENDING, []).append(change)


@event.listens_for(Session, "after_commit")
def _apply_pending(session: Session) -> None:
    for change in session.info.pop(_PENDING, []):
        try:
            change()
        except Exception:
            # shortcut: only logged, CasbinSync.rebuild repairs it at the next startup
            logger.exception("Casbin change failed after the commit")


@event.listens_for(Session, "after_transaction_end")
def _drop_pending(session: Session, transaction: SessionTransaction, *_: Any) -> None:
    # shortcut: a rolled-back begin_nested() keeps its changes, none queues one today
    if transaction.parent is None:
        session.info.pop(_PENDING, None)
