from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from operator import attrgetter
from typing import Any, get_args
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Integer,
    Select,
    String,
    Uuid,
    and_,
    case,
    cast,
    column,
    event,
    false,
    func,
    literal,
    or_,
    select,
    true,
    values,
)
from sqlalchemy.orm import Session, SessionTransaction

from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.role_assignments.output_port.model import (
    DatasetRoleAssignment,
)
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Prototype
from app.core.authz import CasbinPolicies
from app.core.authz.rules import (
    ANY_RESOURCE,
    DATA_PRODUCT_READER_ROLE,
    EVERYONE,
    OUTPUT_PORT_READER_ROLE,
    READER_PERMISSIONS,
    GlobalRole,
    Permission,
    ResourceRole,
    Rule,
    RuleScope,
)
from app.core.logging import logger
from app.data_products.model import DataProduct
from app.data_products.output_ports.model import OutputPort
from app.database.database import UNFILTERED
from app.database.visibility import (
    data_product_visible_to_everyone,
    output_port_visible_to_everyone,
)
from app.groups.model import GroupMembership

_KINDS: tuple[type[Rule], ...] = get_args(Rule)
_QUEUED = "casbin_sync_queued"
_STORED = "casbin_sync_stored"
_LOCK = 0x636173  # pg_advisory_xact_lock key shared by every writer of casbin_rule
_LOCK_TIMEOUT = "5s"


class CasbinSync:
    """Keeps the Casbin rules equal to the ones the database stands for.

    `changed` queues what a write changed. When the transaction commits, under one
    advisory lock, the rules of those scopes are read from the database and replace
    the matching casbin_rule rows in the same transaction; after the commit this
    replica's memory follows the table. The lock orders every replacement by commit,
    so a scope wider than the change is safe, and a rollback leaves the rules alone.
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    @staticmethod
    def rebuild(db: Session) -> None:
        CasbinSync(db)._queue(*(RuleScope(kind, ()) for kind in _KINDS))
        db.commit()
        logger.info("Authorization rebuild done")

    @staticmethod
    def rules(db: Session) -> set[Rule]:
        return {
            source.kind(*row)
            for source in _SOURCES
            for row in db.execute(source.rules, execution_options=UNFILTERED)
        }

    def changed(self, *changes: object) -> None:
        """Replaces the rules of each changed row, and every rule naming each id.

        Pass the row of a role, role assignment, group membership, Data Product or
        Output Port; pass the id of something deleted.
        """
        self._db.flush()
        scopes: list[RuleScope] = []
        for change in changes:
            if isinstance(change, UUID):
                scopes += _naming(change)
            elif of_row := [s.scope(change) for s in _SOURCES if s.reads(change)]:
                scopes += of_row
            else:
                raise TypeError(f"No Casbin rules stand for {type(change).__name__}")
        self._queue(*scopes)

    def _queue(self, *scopes: RuleScope) -> None:
        if not self._db.in_transaction():
            self._db.begin()
        self._db.info.setdefault(_QUEUED, []).extend(scopes)


@dataclass(frozen=True)
class _Source:
    """One table's rows as rules of one kind.

    `keys` reads rule fields from a changed row. A changed row replaces every rule of
    `kind` whose key fields hold the row's values, so leave out fields a write can
    change (an assignment's role): the rule of their old value is replaced too.
    """

    kind: type[Rule]
    rules: Select[*tuple[Any, ...]]
    model: type | None = None
    keys: Mapping[str, Callable[[Any], object]] = field(default_factory=dict)

    def reads(self, row: object) -> bool:
        return self.model is not None and isinstance(row, self.model)

    def scope(self, row: object) -> RuleScope:
        return RuleScope(
            self.kind, tuple((f, str(get(row))) for f, get in self.keys.items())
        )


def _naming(id_: UUID) -> list[RuleScope]:
    return [
        RuleScope(kind, ((f, str(id_)),))
        for kind in _KINDS
        for f in kind._fields
        if f != "action"
    ]


def _subject(role: Role) -> str:
    return EVERYONE if role.prototype == Prototype.EVERYONE else str(role.id)


def _everyone(_: object) -> str:
    return EVERYONE


def _approved(model: Any) -> ColumnElement[bool]:
    return model.decision == DecisionStatus.APPROVED


_READERS = values(
    column("role", String), column("action", Integer), name="readers"
).data([(p.role, int(p.action)) for p in READER_PERMISSIONS])

_SOURCES: tuple[_Source, ...] = (
    _Source(
        Permission,
        select(
            case(
                (Role.prototype == Prototype.EVERYONE, literal(EVERYONE)),
                else_=cast(Role.id, String),
            ).label("role"),
            func.unnest(Role.permissions).label("action"),
        ),
        Role,
        {"role": _subject},
    ),
    _Source(Permission, select(_READERS.c.role, _READERS.c.action)),
    _Source(
        ResourceRole,
        select(
            DataProductRoleAssignment.identity_id.label("identity"),
            DataProductRoleAssignment.role_id.label("role"),
            DataProductRoleAssignment.data_product_id.label("resource"),
        ).where(_approved(DataProductRoleAssignment)),
        DataProductRoleAssignment,
        {
            "identity": attrgetter("identity_id"),
            "resource": attrgetter("data_product_id"),
        },
    ),
    _Source(
        ResourceRole,
        select(
            DatasetRoleAssignment.user_id.label("identity"),
            DatasetRoleAssignment.role_id.label("role"),
            DatasetRoleAssignment.output_port_id.label("resource"),
        ).where(_approved(DatasetRoleAssignment)),
        DatasetRoleAssignment,
        {"identity": attrgetter("user_id"), "resource": attrgetter("output_port_id")},
    ),
    _Source(
        ResourceRole,
        select(
            literal(EVERYONE).label("identity"),
            literal(DATA_PRODUCT_READER_ROLE).label("role"),
            DataProduct.id.label("resource"),
        ).where(data_product_visible_to_everyone(DataProduct)),
        DataProduct,
        {"identity": _everyone, "resource": attrgetter("id")},
    ),
    _Source(
        ResourceRole,
        select(
            literal(EVERYONE).label("identity"),
            literal(OUTPUT_PORT_READER_ROLE).label("role"),
            OutputPort.id.label("resource"),
        ).where(output_port_visible_to_everyone(OutputPort)),
        OutputPort,
        {"identity": _everyone, "resource": attrgetter("id")},
    ),
    _Source(
        ResourceRole,
        select(
            GroupMembership.member_identity_id.label("identity"),
            GroupMembership.group_id.label("role"),
            literal(ANY_RESOURCE).label("resource"),
        ),
        GroupMembership,
        {"identity": attrgetter("member_identity_id"), "role": attrgetter("group_id")},
    ),
    _Source(
        GlobalRole,
        select(
            GlobalRoleAssignment.identity_id.label("identity"),
            GlobalRoleAssignment.role_id.label("role"),
        ).where(_approved(GlobalRoleAssignment)),
        GlobalRoleAssignment,
        {"identity": attrgetter("identity_id")},
    ),
    _Source(
        GlobalRole,
        select(
            GroupMembership.member_identity_id.label("identity"),
            GroupMembership.group_id.label("role"),
        ),
        GroupMembership,
        {"identity": attrgetter("member_identity_id"), "role": attrgetter("group_id")},
    ),
)


def _read(db: Session, scopes: Iterable[RuleScope]) -> set[Rule]:
    rules: set[Rule] = set()
    for source in _SOURCES:
        if of_kind := [scope for scope in scopes if scope.kind is source.kind]:
            rows = source.rules.subquery()
            matches = (
                and_(true(), *(_equals(rows.c[f], v) for f, v in scope.values))
                for scope in of_kind
            )
            rules.update(
                source.kind(*row)
                for row in db.execute(
                    select(rows).where(or_(*matches)), execution_options=UNFILTERED
                )
            )
    return rules


def _equals(column: ColumnElement[Any], value: str) -> ColumnElement[bool]:
    if not isinstance(column.type, Uuid):
        return column == value
    try:
        return column == UUID(value)
    except ValueError:
        return false()


@event.listens_for(Session, "before_commit")
def _store_queued(session: Session) -> None:
    if session.in_nested_transaction():
        return
    if scopes := session.info.get(_QUEUED):
        session.flush()
        session.execute(select(func.set_config("lock_timeout", _LOCK_TIMEOUT, True)))
        session.execute(select(func.pg_advisory_xact_lock(_LOCK)))
        CasbinPolicies.store(session, scopes, _read(session, scopes))
        session.info[_STORED] = session.info.pop(_QUEUED)


@event.listens_for(Session, "after_commit")
def _refresh_stored(session: Session) -> None:
    if session.in_nested_transaction():
        return
    if scopes := session.info.pop(_STORED, None):
        # shortcut: a failed refresh, or one that autoload's load_policy overtakes, leaves
        # this replica stale until its next autoload (or restart when autoload is off);
        # upgrade with LISTEN/NOTIFY in place of autoload and a retried refresh
        try:
            CasbinPolicies().refresh(scopes)
        except Exception:
            logger.exception("Refreshing Casbin rules from the table failed")


@event.listens_for(Session, "after_transaction_end")
def _drop_queued(session: Session, transaction: SessionTransaction, *_: Any) -> None:
    if transaction.parent is None:
        session.info.pop(_QUEUED, None)
        session.info.pop(_STORED, None)
