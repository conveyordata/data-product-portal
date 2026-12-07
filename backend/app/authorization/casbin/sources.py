from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Self, get_args
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Integer,
    Select,
    String,
    case,
    cast,
    column,
    func,
    literal,
    or_,
    select,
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
from app.groups.model import Group, GroupMembership
from app.machine_users.model import MachineUser
from app.users.model import User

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
type NamedRow = User | MachineUser | Group | Role | DataProduct | OutputPort


def rules_in(db: Session, scopes: Sequence[RuleScope]) -> set[Rule]:
    """The rules the database stands for that the scopes match."""
    return {
        rule for source in _SOURCES.values() for rule in source.rules_in(db, scopes)
    }


def scopes_of(row: SourceRow) -> list[RuleScope]:
    """The scopes holding every rule the row stands for."""
    if scopes := [s.scope_of(row) for s in _SOURCES.values() if s.is_changed_by(row)]:
        return scopes
    raise TypeError(f"No Casbin rules stand for {type(row).__name__}")


def scopes_naming(model: type[NamedRow], id_: UUID) -> list[RuleScope]:
    """The scopes holding every rule that names the `model` row with this id."""
    if not (fields := _NAMED_IN.get(model)):
        raise TypeError(f"No Casbin rules name a {model.__name__}")
    return [
        RuleScope(kind, {f: str(id_)})
        for kind in _KINDS
        for f in kind._fields
        if f in fields
    ]


@dataclass(frozen=True)
class _Source:
    """Where the database keeps the rules of one kind.

    `query` selects them with one column per field of `kind`, named and ordered as
    its fields. When a `changed_by` row changes, `fields` gives the field values that
    all its rules share, which is the scope to replace.
    """

    kind: type[Rule]
    query: Select
    changed_by: type | None = None
    fields: Callable[[Any], Mapping[str, object]] = lambda _: {}

    @classmethod
    def readable_by_everyone(
        cls,
        model: type[DataProduct] | type[OutputPort],
        role: str,
        visible: Callable[[Any], ColumnElement[bool]],
    ) -> Self:
        return cls(
            ResourceRole,
            query=select(
                literal(EVERYONE).label("identity"),
                literal(role).label("role"),
                model.id.label("resource"),
            ).where(visible(model)),
            changed_by=model,
            fields=lambda row: {"identity": EVERYONE, "resource": row.id},
        )

    def rules_in(self, db: Session, scopes: Sequence[RuleScope]) -> list[Rule]:
        if not (mine := [s for s in scopes if s.kind is self.kind]):
            return []
        rows = self.query.subquery()
        where = or_(*(s.condition(list(rows.c)) for s in mine))
        result = db.execute(select(rows).where(where), execution_options=UNFILTERED)
        return [self.kind(*row) for row in result.tuples()]

    def is_changed_by(self, row: object) -> bool:
        return self.changed_by is not None and isinstance(row, self.changed_by)

    def scope_of(self, row: object) -> RuleScope:
        return RuleScope(self.kind, {f: str(v) for f, v in self.fields(row).items()})


def _approved(model: Any) -> ColumnElement[bool]:
    return model.decision == DecisionStatus.APPROVED


def _membership(m: GroupMembership) -> dict[str, object]:
    return {"identity": m.member_identity_id, "role": m.group_id}


_READERS = values(
    column("role", String), column("action", Integer), name="readers"
).data([(p.role, int(p.action)) for p in READER_PERMISSIONS])

_SOURCES: Mapping[str, _Source] = {
    "role permissions": _Source(
        Permission,
        query=select(
            case(
                (Role.prototype == Prototype.EVERYONE, literal(EVERYONE)),
                else_=cast(Role.id, String),
            ).label("role"),
            func.unnest(Role.permissions).label("action"),
        ),
        changed_by=Role,
        fields=lambda role: {
            "role": EVERYONE if role.prototype == Prototype.EVERYONE else role.id
        },
    ),
    "reader role permissions": _Source(
        Permission, query=select(_READERS.c.role, _READERS.c.action)
    ),
    "Data Product role assignments": _Source(
        ResourceRole,
        query=select(
            DataProductRoleAssignment.identity_id.label("identity"),
            DataProductRoleAssignment.role_id.label("role"),
            DataProductRoleAssignment.data_product_id.label("resource"),
        ).where(_approved(DataProductRoleAssignment)),
        changed_by=DataProductRoleAssignment,
        fields=lambda a: {"identity": a.identity_id, "resource": a.data_product_id},
    ),
    "Output Port role assignments": _Source(
        ResourceRole,
        query=select(
            DatasetRoleAssignment.user_id.label("identity"),
            DatasetRoleAssignment.role_id.label("role"),
            DatasetRoleAssignment.output_port_id.label("resource"),
        ).where(_approved(DatasetRoleAssignment)),
        changed_by=DatasetRoleAssignment,
        fields=lambda a: {"identity": a.user_id, "resource": a.output_port_id},
    ),
    "Data Products visible to everyone": _Source.readable_by_everyone(
        DataProduct, DATA_PRODUCT_READER_ROLE, data_product_visible_to_everyone
    ),
    "Output Ports visible to everyone": _Source.readable_by_everyone(
        OutputPort, OUTPUT_PORT_READER_ROLE, output_port_visible_to_everyone
    ),
    "resource roles of group members": _Source(
        ResourceRole,
        query=select(
            GroupMembership.member_identity_id.label("identity"),
            GroupMembership.group_id.label("role"),
            literal(ANY_RESOURCE).label("resource"),
        ),
        changed_by=GroupMembership,
        fields=_membership,
    ),
    "global role assignments": _Source(
        GlobalRole,
        query=select(
            GlobalRoleAssignment.identity_id.label("identity"),
            GlobalRoleAssignment.role_id.label("role"),
        ).where(_approved(GlobalRoleAssignment)),
        changed_by=GlobalRoleAssignment,
        fields=lambda a: {"identity": a.identity_id},
    ),
    "global roles of group members": _Source(
        GlobalRole,
        query=select(
            GroupMembership.member_identity_id.label("identity"),
            GroupMembership.group_id.label("role"),
        ),
        changed_by=GroupMembership,
        fields=_membership,
    ),
}

_NAMED_IN: Mapping[type[NamedRow], frozenset[str]] = {
    User: frozenset({"identity"}),
    MachineUser: frozenset({"identity"}),
    Group: frozenset({"identity", "role"}),
    Role: frozenset({"role"}),
    DataProduct: frozenset({"resource"}),
    OutputPort: frozenset({"resource"}),
}
