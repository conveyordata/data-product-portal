from uuid import UUID

from sqlalchemy import event, func, select
from sqlalchemy.orm import Session, SessionTransaction

from app.authorization.casbin.adapter import RuleAdapter
from app.authorization.casbin.enforcer import (  # noqa: TID251
    CasbinEnforcer,
    new_model,
)
from app.authorization.casbin.rules import Rule, RuleFilter, add_rules
from app.authorization.casbin.sources import (
    NamedModel,
    all_rules,
    filters_naming,
    rules_in,
)
from app.core.logging import logger

_CHANGED = "casbin_sync_changed"
_WRITTEN = "casbin_sync_written"
_CASBIN_RULE_LOCK = int.from_bytes(b"casbin")
_LOCK_TIMEOUT = "5s"


class CasbinSync:
    """Keeps the Casbin rules equal to the ones the database stands for.

    `invalidate` marks the rules a write made stale. When the transaction commits, under
    one advisory lock, the rules naming the invalidated ids are read from the database and
    replace the matching Casbin rules through its adapter, in the same transaction;
    after the commit this worker's memory follows the table, and other workers follow
    on their next autoload. A rollback leaves the rules alone.
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    @classmethod
    def rebuild(cls, db: Session) -> None:
        # No timeout: replicas starting together each wait for the other's rebuild.
        _lock_rules(db, timeout="0")
        model = new_model()
        add_rules(model, all_rules(db))
        RuleAdapter(db.connection()).save_policy(model)
        db.commit()
        CasbinEnforcer().reload()
        logger.info("Authorization rebuild done")

    def invalidate(self, model: NamedModel, *ids: UUID) -> None:
        """Name an entity whose id is in every rule the write changed; at commit,
        the rules whose fields `NAMED_IN` says these ids fill are replaced. Reads
        the ids before flushing: flush first when one is a new row's."""
        self._db.flush()
        if not self._db.in_transaction():
            self._db.begin()
        self._db.info.setdefault(_CHANGED, []).extend(filters_naming(model, *ids))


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
    if filters := session.info.get(_CHANGED):
        session.flush()
        _lock_rules(session)
        _replace(_adapter(session), set(filters), rules_in(session, filters))
        session.info[_WRITTEN] = True


def _replace(adapter: RuleAdapter, filters: set[RuleFilter], rules: set[Rule]) -> None:
    for f in filters:
        adapter.remove_rules(f)
    add_rules(adapter, rules)


def _adapter(session: Session) -> RuleAdapter:
    return RuleAdapter(session.connection(), create_table=False)


def _lock_rules(session: Session, timeout: str = _LOCK_TIMEOUT) -> None:
    session.execute(select(func.set_config("lock_timeout", timeout, True)))
    session.execute(select(func.pg_advisory_xact_lock(_CASBIN_RULE_LOCK)))


@event.listens_for(Session, "after_commit")
def _refresh_worker(session: Session) -> None:
    if session.in_nested_transaction():
        return
    written = session.info.pop(_WRITTEN, False)
    if filters := session.info.pop(_CHANGED, None):
        if not written:
            logger.error(
                "Casbin rules were not written: the outer transaction committed while"
                " a savepoint was open; they stay stale until the next rebuild"
            )
        # shortcut: a failed refresh, or one that autoload's load_policy overtakes, leaves
        # this replica stale until its next autoload (or restart when autoload is off);
        # upgrade with LISTEN/NOTIFY in place of autoload and a retried refresh
        try:
            CasbinEnforcer().refresh(filters)
        except Exception:
            logger.exception("Refreshing Casbin rules from the table failed")


@event.listens_for(Session, "after_transaction_end")
def _drop_queued(session: Session, transaction: SessionTransaction) -> None:
    if transaction.parent is None:
        session.info.pop(_CHANGED, None)
        session.info.pop(_WRITTEN, None)
