from uuid import UUID

from sqlalchemy import event, func, select
from sqlalchemy.orm import Session, SessionTransaction

from app.authorization.casbin_rules import (
    ALL_RULES,
    KINDS,
    SourceRow,
    rules_in,
    scopes_mentioning,
    scopes_of,
)
from app.core.authz.authorization import CasbinPolicies  # noqa: TID251
from app.core.authz.rules import RuleScope
from app.core.logging import logger

_TO_WRITE = "casbin_sync_to_write"
_TO_REFRESH = "casbin_sync_to_refresh"
_CASBIN_RULE_LOCK = int.from_bytes(b"casbin")
_LOCK_TIMEOUT = "5s"

type Change = SourceRow | UUID


class CasbinSync:
    """Keeps the Casbin rules equal to the ones the database stands for.

    `changed` queues what a write changed. When the transaction commits, under one
    advisory lock, the rules of those scopes are read from the database and replace
    the matching casbin_rule rows in the same transaction; after the commit this
    worker's memory follows the table, and other workers follow on their next
    autoload. A rollback leaves the rules alone.
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    @staticmethod
    def rebuild(db: Session) -> None:
        _lock_rules(db)
        CasbinPolicies.keep_only(db, (kind.ptype for kind in KINDS))
        # The rules of the kinds kept are replaced when this commits.
        CasbinSync(db)._queue(*ALL_RULES)
        db.commit()
        logger.info("Authorization rebuild done")

    def changed(self, *changes: Change) -> None:
        """Replaces the rules of each changed row, and every rule naming each id.

        Pass the row of a role, role assignment, group membership, Data Product or
        Output Port; pass the id of something deleted.
        """
        self._db.flush()
        scopes: list[RuleScope] = []
        for change in changes:
            if isinstance(change, UUID):
                scopes += scopes_mentioning(change)
            else:
                scopes += scopes_of(change)
        self._queue(*scopes)

    def _queue(self, *scopes: RuleScope) -> None:
        if not self._db.in_transaction():
            self._db.begin()
        self._db.info.setdefault(_TO_WRITE, []).extend(scopes)


# SQLAlchemy calls these in this order: before_commit, after_commit, then
# after_transaction_end, which also runs after a rollback.
@event.listens_for(Session, "before_commit")
def _write_rules(session: Session) -> None:
    if session.in_nested_transaction():
        return
    if scopes := session.info.get(_TO_WRITE):
        session.flush()
        _lock_rules(session)
        CasbinPolicies.replace(session, scopes, rules_in(session, scopes))
        session.info[_TO_REFRESH] = session.info.pop(_TO_WRITE)


def _lock_rules(session: Session) -> None:
    session.execute(select(func.set_config("lock_timeout", _LOCK_TIMEOUT, True)))
    session.execute(select(func.pg_advisory_xact_lock(_CASBIN_RULE_LOCK)))


@event.listens_for(Session, "after_commit")
def _refresh_worker(session: Session) -> None:
    if session.in_nested_transaction():
        return
    if scopes := session.info.pop(_TO_REFRESH, None):
        # shortcut: a failed refresh, or one that autoload's load_policy overtakes, leaves
        # this replica stale until its next autoload (or restart when autoload is off);
        # upgrade with LISTEN/NOTIFY in place of autoload and a retried refresh
        try:
            CasbinPolicies().refresh(scopes)
        except Exception:
            logger.exception("Refreshing Casbin rules from the table failed")


@event.listens_for(Session, "after_transaction_end")
def _drop_queued(session: Session, transaction: SessionTransaction) -> None:
    if transaction.parent is None:
        session.info.pop(_TO_WRITE, None)
        session.info.pop(_TO_REFRESH, None)
