from collections.abc import Callable, Mapping, Sequence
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
    false,
    func,
    literal,
    or_,
    select,
    true,
    values,
)
from sqlalchemy.orm import Session

from app.authorization.casbin.rules import (
    GlobalRole,
    Permission,
    ResourceRole,
    Rule,
    RuleScope,
)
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
from app.core.authz.actions import AuthorizationAction
from app.data_products.model import DataProduct
from app.data_products.output_ports.model import OutputPort
from app.database.database import UNFILTERED
from app.database.visibility import (
    data_product_visible_to_everyone,
    output_port_visible_to_everyone,
)
from app.groups.model import GroupMembership

EVERYONE = "*"
ANY_RESOURCE = "*"
DATA_PRODUCT_READER_ROLE = "/role/data-product-reader"
OUTPUT_PORT_READER_ROLE = "/role/output-port-reader"

READER_PERMISSIONS = (
    Permission(
        DATA_PRODUCT_READER_ROLE, AuthorizationAction.HIDDEN__DATA_PRODUCT__READ
    ),
    Permission(OUTPUT_PORT_READER_ROLE, AuthorizationAction.HIDDEN__OUTPUT_PORT__READ),
)

_KINDS: tuple[type[Rule], ...] = get_args(Rule)
ALL_SCOPES = tuple(RuleScope(kind) for kind in _KINDS)

type SourceRow = (
    Role
    | DataProductRoleAssignment
    | DatasetRoleAssignment
    | GlobalRoleAssignment
    | GroupMembership
    | DataProduct
    | OutputPort
)


def rules_in(db: Session, scopes: Sequence[RuleScope]) -> set[Rule]:
    """The rules the database stands for that the scopes match."""
    rules: set[Rule] = set()
    for source in _SOURCES:
        if of_kind := [scope for scope in scopes if scope.kind is source.kind]:
            rows = source.query.subquery()
            matches = (
                and_(true(), *(_equals(rows.c[f], v) for f, v in scope.fields.items()))
                for scope in of_kind
            )
            rules.update(
                source.kind(*row)
                for row in db.execute(
                    select(rows).where(or_(*matches)), execution_options=UNFILTERED
                ).tuples()
            )
    return rules


def scopes_of(row: SourceRow) -> list[RuleScope]:
    """The scopes holding every rule the row stands for."""
    if scopes := [s.scope(row) for s in _SOURCES if s.built_from(row)]:
        return scopes
    raise TypeError(f"No Casbin rules stand for {type(row).__name__}")


def scopes_mentioning(id_: UUID) -> list[RuleScope]:
    return [
        RuleScope(kind, {f: str(id_)})
        for kind in _KINDS
        for f in kind._fields
        if f != "action"
    ]


@dataclass(frozen=True)
class _Source:
    """Where the database keeps the rules of one kind.

    `query` selects them with one column per field of `kind`, named and ordered as
    its fields. When a `model` row changes, `fields_from_row` gives the fields that
    all its rules share, which is the scope to replace.
    """

    kind: type[Rule]
    query: Select
    model: type | None = None
    fields_from_row: Mapping[str, Callable[[Any], object]] = field(default_factory=dict)

    def built_from(self, row: object) -> bool:
        return self.model is not None and isinstance(row, self.model)

    def scope(self, row: object) -> RuleScope:
        return RuleScope(
            self.kind, {f: str(get(row)) for f, get in self.fields_from_row.items()}
        )


def _subject(role: Role) -> str:
    return EVERYONE if role.prototype == Prototype.EVERYONE else str(role.id)


def _everyone(_: object) -> str:
    return EVERYONE


def _approved(model: Any) -> ColumnElement[bool]:
    return model.decision == DecisionStatus.APPROVED


def _readable_by_everyone(
    model: type[DataProduct] | type[OutputPort],
    role: str,
    visible: Callable[[Any], ColumnElement[bool]],
) -> _Source:
    return _Source(
        ResourceRole,
        select(
            literal(EVERYONE).label("identity"),
            literal(role).label("role"),
            model.id.label("resource"),
        ).where(visible(model)),
        model,
        {"identity": _everyone, "resource": attrgetter("id")},
    )


_MEMBERSHIP_FIELDS = {
    "identity": attrgetter("member_identity_id"),
    "role": attrgetter("group_id"),
}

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
    _readable_by_everyone(
        DataProduct, DATA_PRODUCT_READER_ROLE, data_product_visible_to_everyone
    ),
    _readable_by_everyone(
        OutputPort, OUTPUT_PORT_READER_ROLE, output_port_visible_to_everyone
    ),
    _Source(
        ResourceRole,
        select(
            GroupMembership.member_identity_id.label("identity"),
            GroupMembership.group_id.label("role"),
            literal(ANY_RESOURCE).label("resource"),
        ),
        GroupMembership,
        _MEMBERSHIP_FIELDS,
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
        _MEMBERSHIP_FIELDS,
    ),
)


def _equals(column: ColumnElement[Any], value: str) -> ColumnElement[bool]:
    if not isinstance(column.type, Uuid):
        return column == value
    # Scope values are strings, and "*" (everyone, any resource) is never a UUID.
    try:
        return column == UUID(value)
    except ValueError:
        return false()
