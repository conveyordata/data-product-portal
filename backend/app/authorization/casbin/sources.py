from collections.abc import Iterable, Mapping, Sequence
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
    ANY_RESOURCE,
    EVERYONE,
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
from app.database.database import UNFILTERED, Base
from app.database.visibility import (
    data_product_visible_to_everyone,
    output_port_visible_to_everyone,
)
from app.groups.model import Group, GroupMembership
from app.identities.model import Identity

DATA_PRODUCT_READER_ROLE = "/role/data-product-reader"
OUTPUT_PORT_READER_ROLE = "/role/output-port-reader"

type NamedModel = type[Identity] | type[Role] | type[DataProduct] | type[OutputPort]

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
        ).where(DataProductRoleAssignment.decision == DecisionStatus.APPROVED),
        select(
            DatasetRoleAssignment.user_id.label("identity"),
            DatasetRoleAssignment.role_id.label("role"),
            DatasetRoleAssignment.output_port_id.label("resource"),
        ).where(DatasetRoleAssignment.decision == DecisionStatus.APPROVED),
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
        RuleField(GlobalRole, "identity"),
        RuleField(GlobalRole, "role"),
    ),
    Identity: (RuleField(ResourceRole, "identity"), RuleField(GlobalRole, "identity")),
    Role: (RuleField(Permission, "role"),),
    DataProduct: (RuleField(ResourceRole, "resource"),),
    OutputPort: (RuleField(ResourceRole, "resource"),),
}

NAMED_WITHOUT_ID: Mapping[NamedModel, tuple[RuleFilter, ...]] = {
    Role: (RuleFilter(Permission, "role", EVERYONE),),
}


class Scope(NamedTuple):
    model: NamedModel
    id: InstrumentedAttribute[UUID]


type Named = tuple[NamedModel, UUID]


INVALIDATES: Mapping[type[Base], Scope] = {
    DataProductRoleAssignment: Scope(
        DataProduct, DataProductRoleAssignment.data_product_id
    ),
    DatasetRoleAssignment: Scope(OutputPort, DatasetRoleAssignment.output_port_id),
    GlobalRoleAssignment: Scope(Identity, GlobalRoleAssignment.identity_id),
    GroupMembership: Scope(Identity, GroupMembership.member_identity_id),
    Group: Scope(Group, Group.id),
    Identity: Scope(Identity, Identity.id),
    Role: Scope(Role, Role.id),
    DataProduct: Scope(DataProduct, DataProduct.id),
    OutputPort: Scope(OutputPort, OutputPort.id),
}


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


def invalidated_by(*rows: Base) -> list[Named]:
    named: list[Named] = []
    for row in rows:
        scope = _for_model(INVALIDATES, type(row))
        if scope is None:
            raise TypeError(f"No Casbin rule stands for a {type(row).__name__}")
        named.append((scope.model, getattr(row, scope.id.key)))
    return named


def filters_for(named: Iterable[Named]) -> list[RuleFilter]:
    return list(
        dict.fromkeys(
            f
            for model, id_ in dict.fromkeys(named)
            for f in _filters_naming(model, id_)
        )
    )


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
        for scope in INVALIDATES.values()
        if _for_model(NAMED_IN, scope.model) is None
    ]:
        raise ValueError(f"INVALIDATES names models missing from NAMED_IN: {unnamed}")


_check_every_source_is_invalidated()
