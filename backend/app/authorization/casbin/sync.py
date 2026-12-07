from uuid import UUID

from sqlalchemy import event, func, select
from sqlalchemy.orm import Session, SessionTransaction

from app.authorization.casbin.enforcer import CasbinEnforcer  # noqa: TID251
from app.authorization.casbin.rules import RuleScope
from app.authorization.casbin.sources import (
    ALL_SCOPES,
    NamedRow,
    SourceRow,
    rules_in,
    scopes_naming,
    scopes_of,
)
from app.authorization.casbin.table import CasbinRuleTable  # noqa: TID251
from app.core.logging import logger

_CHANGED = "casbin_sync_changed"
_WRITTEN = "casbin_sync_written"
_CASBIN_RULE_LOCK = int.from_bytes(b"casbin")
_LOCK_TIMEOUT = "5s"


class CasbinSync:
    """Keeps the Casbin rules equal to the ones the database stands for.

    `changed` and `deleted` queue what a write changed. When the transaction commits,
    under one advisory lock, the rules of those scopes are read from the database and
    replace the matching casbin_rule rows in the same transaction; after the commit
    this worker's memory follows the table, and other workers follow on their next
    autoload. A rollback leaves the rules alone.
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    @classmethod
    def rebuild(cls, db: Session) -> None:
        # No timeout: replicas starting together each wait for the other's rebuild.
        _lock_rules(db, timeout="0")
        # No migration owns casbin_rule: on a fresh database nothing has created it yet.
        CasbinRuleTable.table.create(db.connection(), checkfirst=True)
        CasbinRuleTable.clear(db)
        cls(db)._queue(*ALL_SCOPES)
        db.commit()
        logger.info("Authorization rebuild done")

    def changed(self, *rows: SourceRow) -> None:
        """Replaces the rules each row stands for, whether it was written or deleted:
        a role, role assignment, group membership, Data Product or Output Port.

        When deleting a row takes others with it, as a role takes its assignments,
        use `deleted`: this only covers the row's own rules."""
        self._db.flush()
        self._queue(*(scope for row in rows for scope in scopes_of(row)))

    def deleted(self, model: type[NamedRow], *ids: UUID) -> None:
        """Replaces every rule naming the deleted `model` rows with these ids,
        including the rules of rows deleted along with them."""
        self._db.flush()
        self._queue(*(scope for id_ in ids for scope in scopes_naming(model, id_)))

    def _queue(self, *scopes: RuleScope) -> None:
        if not self._db.in_transaction():
            self._db.begin()
        self._db.info.setdefault(_CHANGED, []).extend(scopes)


# SQLAlchemy calls these in this order: before_commit, after_commit, then
# after_transaction_end, which also runs after a rollback.
@event.listens_for(Session, "before_commit")
def _write_rules(session: Session) -> None:
    # shortcut: committing the outer transaction itself while a savepoint is open (not
    # session.commit(), which releases the savepoint first) runs this hook only inside
    # the savepoint, so the rules are not written (_refresh_worker logs it); upgrade if
    # a writer ever commits that way
    if session.in_nested_transaction():
        return
    if scopes := session.info.get(_CHANGED):
        session.flush()
        _lock_rules(session)
        CasbinRuleTable.replace(session, scopes, rules_in(session, scopes))
        session.info[_WRITTEN] = True


def _lock_rules(session: Session, timeout: str = _LOCK_TIMEOUT) -> None:
    session.execute(select(func.set_config("lock_timeout", timeout, True)))
    session.execute(select(func.pg_advisory_xact_lock(_CASBIN_RULE_LOCK)))


@event.listens_for(Session, "after_commit")
def _refresh_worker(session: Session) -> None:
    if session.in_nested_transaction():
        return
    written = session.info.pop(_WRITTEN, False)
    if scopes := session.info.pop(_CHANGED, None):
        if not written:
            logger.error(
                "Casbin rules were not written: the outer transaction committed while"
                " a savepoint was open; they stay stale until the next rebuild"
            )
        # shortcut: a failed refresh, or one that autoload's load_policy overtakes, leaves
        # this replica stale until its next autoload (or restart when autoload is off);
        # upgrade with LISTEN/NOTIFY in place of autoload and a retried refresh
        try:
            CasbinEnforcer().refresh(scopes)
        except Exception:
            logger.exception("Refreshing Casbin rules from the table failed")


@event.listens_for(Session, "after_transaction_end")
def _drop_queued(session: Session, transaction: SessionTransaction) -> None:
    if transaction.parent is None:
        session.info.pop(_CHANGED, None)
        session.info.pop(_WRITTEN, None)
