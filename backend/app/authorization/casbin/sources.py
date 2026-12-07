from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Integer,
    Select,
    String,
    Uuid,
    column,
    false,
    func,
    literal,
    or_,
    select,
    values,
)
from sqlalchemy.orm import Session

from app.authorization.casbin.rules import (
    ANY_RESOURCE,
    EVERYONE,
    GlobalRole,
    Permission,
    ResourceRole,
    Rule,
    RuleField,
    RuleFilter,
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


def all_rules(db: Session) -> set[Rule]:
    return {
        kind(**row)
        for kind, queries in SOURCES.items()
        for query in queries
        for row in db.execute(query, execution_options=UNFILTERED).mappings()
    }


def rules_in(db: Session, filters: Sequence[RuleFilter]) -> set[Rule]:
    rules: set[Rule] = set()
    for kind, queries in SOURCES.items():
        if not (mine := [f for f in filters if f.kind is kind]):
            continue
        for query in queries:
            rows = query.subquery()
            where = or_(*(_equals(rows.c[f.field], f.value) for f in mine))
            result = db.execute(select(rows).where(where), execution_options=UNFILTERED)
            rules |= {kind(**row) for row in result.mappings()}
    return rules


def filters_naming(model: NamedModel, *ids: UUID) -> list[RuleFilter]:
    fields = _for_model(NAMED_IN, model)
    if fields is None:
        raise TypeError(f"No Casbin rule names a {model.__name__}")
    filters = [
        RuleFilter(field.kind, field.field, str(id_)) for id_ in ids for field in fields
    ]
    if ids:
        filters.extend(_for_model(NAMED_WITHOUT_ID, model) or ())
    return filters


def _for_model[T](table: Mapping[NamedModel, T], model: NamedModel) -> T | None:
    return next((table[m] for m in model.__mro__ if m in table), None)


def _equals(column: ColumnElement[Any], value: str) -> ColumnElement[bool]:
    if not isinstance(column.type, Uuid):
        return column == value
    try:
        return column == UUID(value)
    except ValueError:
        return false()
