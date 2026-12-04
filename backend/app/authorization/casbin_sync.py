from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Self, get_args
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

type RoleAssignment = (
    DataProductRoleAssignment | DatasetRoleAssignment | GlobalRoleAssignment
)

_KINDS: tuple[type[Rule], ...] = get_args(Rule)
_QUEUED = "casbin_sync_queued"
_READ = "casbin_sync_read"


@dataclass(frozen=True)
class _Scope:
    """The rules of one kind whose named fields hold the given values."""

    kind: type[Rule]
    values: tuple[tuple[str, str], ...]

    def casbin_filter(self) -> tuple[str, dict[int, str]]:
        fields = self.kind._fields
        return self.kind.ptype, {fields.index(f): v for f, v in self.values}


class CasbinSync:
    """Keeps the Casbin rules equal to the ones the database stands for.

    `rebuild` replaces every rule. The other methods replace the rules of what a
    write changed, read when its transaction commits. Pass only what the write
    changed, which it holds locked, so no other transaction changes those rows
    between the read and the commit; a wider set could restore a rule another
    transaction just removed. Methods that read ids from objects flush first, so
    objects created in this transaction have them.
    """

    def __init__(self, db: Session, *, after_commit: bool) -> None:
        self._db = db
        self._after_commit = after_commit

    @classmethod
    def after_commit(cls, db: Session) -> Self:
        """Replaces the rules after `db` commits, and not at all on a rollback."""
        return cls(db, after_commit=True)

    @staticmethod
    def rebuild(db: Session) -> None:
        rules = CasbinSync.rules(db)
        added, removed = CasbinPolicies().replace_all(rules)
        logger.info(
            f"Authorization rebuild done - the casbin table now contains {len(rules)} rows"
            f" ({added} added, {removed} removed)"
        )

    @staticmethod
    def rules(db: Session) -> set[Rule]:
        return {
            kind(*row)
            for kind, statement in _sources()
            for row in db.execute(statement, execution_options=UNFILTERED)
        }

    def role(self, role: Role) -> None:
        subject = EVERYONE if role.prototype == Prototype.EVERYONE else str(role.id)
        self._replace(_Scope(Permission, (("role", subject),)))

    def assignment(self, assignment: RoleAssignment) -> None:
        self._db.flush()
        self._grants(assignment, [assignment.role_id])

    @contextmanager
    def changing(self, assignment: RoleAssignment) -> Iterator[None]:
        """Replaces the grants of the assignment's roles before and after the block."""
        previous_role_id = assignment.role_id
        yield
        self._db.flush()
        self._grants(assignment, [previous_role_id, assignment.role_id])

    def membership(self, group_id: UUID, member_ids: Iterable[UUID]) -> None:
        self._replace(
            *(
                _Scope(kind, _values(member_id, group_id))
                for member_id in member_ids
                for kind in (ResourceRole, GlobalRole)
            )
        )

    def visibility(self, *resources: DataProduct | OutputPort) -> None:
        self._db.flush()
        self._replace(
            *(
                _Scope(ResourceRole, (("identity", EVERYONE), ("resource", str(r.id))))
                for r in resources
            )
        )

    def removed(self, *ids: UUID) -> None:
        """Replaces every rule naming a removed identity, role or resource."""
        self._replace(
            *(
                _Scope(kind, ((field, str(id_)),))
                for id_ in ids
                for kind in _KINDS
                for field in kind._fields
                if field != "action"
            )
        )

    def _grants(self, assignment: RoleAssignment, role_ids: Iterable[object]) -> None:
        identity: object
        resource: object
        match assignment:
            case DataProductRoleAssignment():
                identity, resource = assignment.identity_id, assignment.data_product_id
            case DatasetRoleAssignment():
                identity, resource = assignment.user_id, assignment.output_port_id
            case GlobalRoleAssignment():
                identity, resource = assignment.identity_id, None
        self._replace(
            *(
                _Scope(ResourceRole, _values(identity, role_id, resource))
                if resource
                else _Scope(GlobalRole, _values(identity, role_id))
                for role_id in set(role_ids)
                if role_id
            )
        )

    def _replace(self, *scopes: _Scope) -> None:
        if not self._after_commit:
            self._db.flush()
            CasbinPolicies().replace_matching(*_read(self._db, scopes))
            return
        if not self._db.in_transaction():
            self._db.begin()
        self._db.info.setdefault(_QUEUED, []).extend(scopes)


def _values(
    identity: object, role: object, resource: object = None
) -> tuple[tuple[str, str], ...]:
    named = {"identity": identity, "role": role, "resource": resource}
    return tuple((field, str(value)) for field, value in named.items() if value)


type _Read = tuple[list[tuple[str, dict[int, str]]], set[Rule]]


def _read(db: Session, scopes: Iterable[_Scope]) -> _Read:
    scopes = list(scopes)
    rules: set[Rule] = set()
    for kind, statement in _sources():
        if of_kind := [scope for scope in scopes if scope.kind is kind]:
            source = statement.subquery()
            matches = (
                and_(*(_equals(source.c[f], v) for f, v in scope.values))
                for scope in of_kind
            )
            rows = db.execute(
                select(source).where(or_(*matches)), execution_options=UNFILTERED
            )
            rules.update(kind(*row) for row in rows)
    return [scope.casbin_filter() for scope in scopes], rules


def _equals(column: ColumnElement[Any], value: str) -> ColumnElement[bool]:
    if not isinstance(column.type, Uuid):
        return column == value
    try:
        return column == UUID(value)
    except ValueError:
        return false()


def _sources() -> Iterator[tuple[type[Rule], Select[*tuple[Any, ...]]]]:
    approved = DecisionStatus.APPROVED
    yield (
        Permission,
        select(
            case(
                (Role.prototype == Prototype.EVERYONE, literal(EVERYONE)),
                else_=cast(Role.id, String),
            ).label("role"),
            func.unnest(Role.permissions).label("action"),
        ),
    )
    readers = values(
        column("role", String), column("action", Integer), name="readers"
    ).data([(p.role, int(p.action)) for p in READER_PERMISSIONS])
    yield Permission, select(readers.c.role, readers.c.action)
    yield (
        ResourceRole,
        select(
            DataProductRoleAssignment.identity_id.label("identity"),
            DataProductRoleAssignment.role_id.label("role"),
            DataProductRoleAssignment.data_product_id.label("resource"),
        ).where(DataProductRoleAssignment.decision == approved),
    )
    yield (
        ResourceRole,
        select(
            DatasetRoleAssignment.user_id.label("identity"),
            DatasetRoleAssignment.role_id.label("role"),
            DatasetRoleAssignment.output_port_id.label("resource"),
        ).where(DatasetRoleAssignment.decision == approved),
    )
    yield (
        ResourceRole,
        select(
            literal(EVERYONE).label("identity"),
            literal(DATA_PRODUCT_READER_ROLE).label("role"),
            DataProduct.id.label("resource"),
        ).where(data_product_visible_to_everyone(DataProduct)),
    )
    yield (
        ResourceRole,
        select(
            literal(EVERYONE).label("identity"),
            literal(OUTPUT_PORT_READER_ROLE).label("role"),
            OutputPort.id.label("resource"),
        ).where(output_port_visible_to_everyone(OutputPort)),
    )
    yield (
        ResourceRole,
        select(
            GroupMembership.member_identity_id.label("identity"),
            GroupMembership.group_id.label("role"),
            literal(ANY_RESOURCE).label("resource"),
        ),
    )
    yield (
        GlobalRole,
        select(
            GlobalRoleAssignment.identity_id.label("identity"),
            GlobalRoleAssignment.role_id.label("role"),
        ).where(GlobalRoleAssignment.decision == approved),
    )
    yield (
        GlobalRole,
        select(
            GroupMembership.member_identity_id.label("identity"),
            GroupMembership.group_id.label("role"),
        ),
    )


@event.listens_for(Session, "before_commit")
def _read_queued(session: Session) -> None:
    if session.in_nested_transaction():
        return
    if scopes := session.info.pop(_QUEUED, None):
        session.flush()
        session.info[_READ] = _read(session, scopes)


@event.listens_for(Session, "after_commit")
def _apply_read(session: Session) -> None:
    if session.in_nested_transaction():
        return
    if read := session.info.pop(_READ, None):
        try:
            CasbinPolicies().replace_matching(*read)
        except Exception:
            # shortcut: only logged, CasbinSync.rebuild repairs it at the next startup;
            # so do two commits on the same rows whose replacements land out of order
            logger.exception("Replacing Casbin rules failed after the commit")


@event.listens_for(Session, "after_transaction_end")
def _drop_queued(session: Session, transaction: SessionTransaction, *_: Any) -> None:
    if transaction.parent is None:
        session.info.pop(_QUEUED, None)
        session.info.pop(_READ, None)
