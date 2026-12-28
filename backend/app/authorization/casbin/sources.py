from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, NamedTuple
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Integer,
    Select,
    String,
    Table,
    Uuid,
    column,
    func,
    inspect,
    literal,
    or_,
    select,
    values,
)
from sqlalchemy.orm import InstrumentedAttribute, Session
from sqlalchemy.sql.util import find_tables

from app.authorization.casbin.rules import (
    ANY_DOMAIN,
    ANY_RESOURCE,
    EVERYONE,
    DomainRole,
    GlobalRole,
    Permission,
    ResourceRole,
    Rule,
    RuleField,
    RuleFilter,
    by_field,
)
from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.domain.model import DomainRoleAssignment
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.role_assignments.output_port.model import (
    DatasetRoleAssignment,
)
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Prototype
from app.configuration.domains.model import Domain
from app.core.authz.actions import AuthorizationAction
from app.data_products.model import DataProduct
from app.data_products.output_ports.model import OutputPort
from app.database.database import UNFILTERED, Base
from app.database.visibility import (
    data_product_visible_to_everyone,
    output_port_visible_to_everyone,
)
from app.groups.model import Group, GroupMembership
from app.identities.model import Identity

DATA_PRODUCT_READER_ROLE = "/role/data-product-reader"
OUTPUT_PORT_READER_ROLE = "/role/output-port-reader"

type NamedModel = (
    type[Identity] | type[Role] | type[Domain] | type[DataProduct] | type[OutputPort]
)

SOURCES: Mapping[type[Rule], tuple[Select, ...]] = {
    Permission: (
        select(
            literal(EVERYONE).label("role"),
            func.unnest(Role.permissions).label("action"),
        ).where(Role.prototype == Prototype.EVERYONE),
        select(
            Role.id.label("role"),
            func.unnest(Role.permissions).label("action"),
        ).where(Role.prototype.is_distinct_from(Prototype.EVERYONE)),
        select(
            values(
                column("role", String), column("action", Integer), name="readers"
            ).data(
                [
                    (
                        DATA_PRODUCT_READER_ROLE,
                        int(AuthorizationAction.HIDDEN__DATA_PRODUCT__READ),
                    ),
                    (
                        OUTPUT_PORT_READER_ROLE,
                        int(AuthorizationAction.HIDDEN__OUTPUT_PORT__READ),
                    ),
                ]
            )
        ),
    ),
    ResourceRole: (
        select(
            DataProductRoleAssignment.identity_id.label("identity"),
            DataProductRoleAssignment.role_id.label("role"),
            DataProductRoleAssignment.data_product_id.label("resource"),
        ).where(
            DataProductRoleAssignment.decision == DecisionStatus.APPROVED,
            DataProductRoleAssignment.role_id.is_not(None),
        ),
        select(
            DatasetRoleAssignment.user_id.label("identity"),
            DatasetRoleAssignment.role_id.label("role"),
            DatasetRoleAssignment.output_port_id.label("resource"),
        ).where(
            DatasetRoleAssignment.decision == DecisionStatus.APPROVED,
            DatasetRoleAssignment.role_id.is_not(None),
        ),
        select(
            literal(EVERYONE).label("identity"),
            literal(DATA_PRODUCT_READER_ROLE).label("role"),
            DataProduct.id.label("resource"),
        ).where(data_product_visible_to_everyone(DataProduct)),
        select(
            literal(EVERYONE).label("identity"),
            literal(OUTPUT_PORT_READER_ROLE).label("role"),
            OutputPort.id.label("resource"),
        ).where(output_port_visible_to_everyone(OutputPort)),
        select(
            GroupMembership.member_identity_id.label("identity"),
            GroupMembership.group_id.label("role"),
            literal(ANY_RESOURCE).label("resource"),
        ),
    ),
    DomainRole: (
        select(
            DomainRoleAssignment.identity_id.label("identity"),
            DomainRoleAssignment.role_id.label("role"),
            DomainRoleAssignment.domain_id.label("domain"),
        ),
        select(
            GroupMembership.member_identity_id.label("identity"),
            GroupMembership.group_id.label("role"),
            literal(ANY_DOMAIN).label("domain"),
        ),
    ),
    GlobalRole: (
        select(
            GlobalRoleAssignment.identity_id.label("identity"),
            GlobalRoleAssignment.role_id.label("role"),
        ).where(GlobalRoleAssignment.decision == DecisionStatus.APPROVED),
        select(
            GroupMembership.member_identity_id.label("identity"),
            GroupMembership.group_id.label("role"),
        ),
    ),
}

NAMED_IN: Mapping[NamedModel, tuple[RuleField, ...]] = {
    Group: (
        RuleField(ResourceRole, "identity"),
        RuleField(ResourceRole, "role"),
        RuleField(DomainRole, "identity"),
        RuleField(DomainRole, "role"),
        RuleField(GlobalRole, "identity"),
        RuleField(GlobalRole, "role"),
    ),
    Identity: (
        RuleField(ResourceRole, "identity"),
        RuleField(DomainRole, "identity"),
        RuleField(GlobalRole, "identity"),
    ),
    Role: (RuleField(Permission, "role"),),
    Domain: (RuleField(DomainRole, "domain"),),
    DataProduct: (RuleField(ResourceRole, "resource"),),
    OutputPort: (RuleField(ResourceRole, "resource"),),
}

NAMED_WITHOUT_ID: Mapping[NamedModel, tuple[RuleFilter, ...]] = {
    Role: (RuleFilter(Permission, "role", EVERYONE),),
}


@dataclass(frozen=True, slots=True)
class Scope:
    model: NamedModel
    id: InstrumentedAttribute[UUID]


class Invalidates(NamedTuple):
    own: Scope
    parent: Scope | None = None


type Named = tuple[NamedModel, UUID]
type Invalidated = tuple[Named, Named | None]


INVALIDATES: Mapping[type[Base], Invalidates] = {
    DataProductRoleAssignment: Invalidates(
        Scope(DataProduct, DataProductRoleAssignment.data_product_id)
    ),
    DatasetRoleAssignment: Invalidates(
        Scope(OutputPort, DatasetRoleAssignment.output_port_id)
    ),
    DomainRoleAssignment: Invalidates(Scope(Domain, DomainRoleAssignment.domain_id)),
    GlobalRoleAssignment: Invalidates(
        Scope(Identity, GlobalRoleAssignment.identity_id)
    ),
    GroupMembership: Invalidates(
        Scope(Identity, GroupMembership.member_identity_id),
        Scope(Group, GroupMembership.group_id),
    ),
    Group: Invalidates(Scope(Group, Group.id)),
    Identity: Invalidates(Scope(Identity, Identity.id)),
    Role: Invalidates(Scope(Role, Role.id)),
    Domain: Invalidates(Scope(Domain, Domain.id)),
    DataProduct: Invalidates(Scope(DataProduct, DataProduct.id)),
    OutputPort: Invalidates(Scope(OutputPort, OutputPort.id)),
}

_NAME_THE_PARENT_ABOVE = 50


def all_rules(db: Session) -> set[Rule]:
    return {
        kind(**row)
        for kind, queries in SOURCES.items()
        for query in queries
        for row in db.execute(query, execution_options=UNFILTERED).mappings()
    }


def rules_in(db: Session, filters: Sequence[RuleFilter]) -> set[Rule]:
    rules: set[Rule] = set()
    grouped = by_field(filters)
    for kind, queries in SOURCES.items():
        if not (mine := {f: v for f, v in grouped.items() if f.kind is kind}):
            continue
        for query in queries:
            rows = query.subquery()
            where = or_(*(_in(rows.c[f.field], values) for f, values in mine.items()))
            result = db.execute(select(rows).where(where), execution_options=UNFILTERED)
            rules |= {kind(**row) for row in result.mappings()}
    return rules


def invalidated_by(*rows: Base) -> list[Invalidated]:
    invalidated: list[Invalidated] = []
    for row in rows:
        invalidates = _for_model(INVALIDATES, type(row))
        if invalidates is None:
            raise TypeError(f"No Casbin rule stands for a {type(row).__name__}")
        own, parent = invalidates
        invalidated.append(
            (_named(row, own), None if parent is None else _named(row, parent))
        )
    return invalidated


def filters_for(invalidated: Iterable[Invalidated]) -> list[RuleFilter]:
    owns_by_parent: defaultdict[Named | None, dict[Named, None]] = defaultdict(dict)
    for own, parent in invalidated:
        owns_by_parent[parent][own] = None
    named = [
        name
        for parent, owns in owns_by_parent.items()
        for name in (
            [parent] if parent and len(owns) > _NAME_THE_PARENT_ABOVE else owns
        )
    ]
    return list(
        dict.fromkeys(f for model, id_ in named for f in _filters_naming(model, id_))
    )


def _named(row: Base, scope: Scope) -> Named:
    return scope.model, getattr(row, scope.id.key)


def _filters_naming(model: NamedModel, id_: UUID) -> list[RuleFilter]:
    fields = _for_model(NAMED_IN, model) or ()
    return [RuleFilter(field.kind, field.field, str(id_)) for field in fields] + list(
        _for_model(NAMED_WITHOUT_ID, model) or ()
    )


def _for_model[K: type, T](table: Mapping[K, T], model: type) -> T | None:
    return next(
        (value for m in model.__mro__ for key, value in table.items() if key is m),
        None,
    )


def _in(column: ColumnElement[Any], values: list[str]) -> ColumnElement[bool]:
    if not isinstance(column.type, Uuid):
        return column.in_(values)
    return column.in_([UUID(value) for value in values if _is_uuid(value)])


def _is_uuid(value: str) -> bool:
    try:
        UUID(value)
    except ValueError:
        return False
    return True


def _check_every_source_is_invalidated() -> None:
    read = {
        table
        for queries in SOURCES.values()
        for query in queries
        for table in find_tables(query, check_columns=True)
        if isinstance(table, Table)
    }
    written = {table for model in INVALIDATES for table in inspect(model).tables}
    if unlisted := sorted(table.name for table in read - written):
        raise ValueError(
            f"Casbin rules read tables missing from INVALIDATES: {unlisted}"
        )
    if unnamed := [
        scope
        for invalidates in INVALIDATES.values()
        for scope in invalidates
        if scope is not None and _for_model(NAMED_IN, scope.model) is None
    ]:
        raise ValueError(f"INVALIDATES names models missing from NAMED_IN: {unnamed}")


_check_every_source_is_invalidated()
