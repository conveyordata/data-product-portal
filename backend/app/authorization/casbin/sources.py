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
    Filter,
    GlobalRole,
    Permission,
    ResourceRole,
    Rule,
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

EVERYONE = "*"
ANY_RESOURCE = "*"
DATA_PRODUCT_READER_ROLE = "/role/data-product-reader"
OUTPUT_PORT_READER_ROLE = "/role/output-port-reader"

type NamedModel = type[Identity] | type[Role] | type[DataProduct] | type[OutputPort]

_READERS = values(
    column("role", String), column("action", Integer), name="readers"
).data(
    [
        (DATA_PRODUCT_READER_ROLE, int(AuthorizationAction.HIDDEN__DATA_PRODUCT__READ)),
        (OUTPUT_PORT_READER_ROLE, int(AuthorizationAction.HIDDEN__OUTPUT_PORT__READ)),
    ]
)

EVERYONE_ROLE_PERMISSIONS = select(
    literal(EVERYONE).label("role"),
    func.unnest(Role.permissions).label("action"),
).where(Role.prototype == Prototype.EVERYONE)

ROLE_PERMISSIONS = select(
    Role.id.label("role"),
    func.unnest(Role.permissions).label("action"),
).where(Role.prototype.is_distinct_from(Prototype.EVERYONE))

READER_ROLE_PERMISSIONS = select(_READERS.c.role, _READERS.c.action)

DATA_PRODUCT_ROLE_ASSIGNMENTS = select(
    DataProductRoleAssignment.identity_id.label("identity"),
    DataProductRoleAssignment.role_id.label("role"),
    DataProductRoleAssignment.data_product_id.label("resource"),
).where(DataProductRoleAssignment.decision == DecisionStatus.APPROVED)

OUTPUT_PORT_ROLE_ASSIGNMENTS = select(
    DatasetRoleAssignment.user_id.label("identity"),
    DatasetRoleAssignment.role_id.label("role"),
    DatasetRoleAssignment.output_port_id.label("resource"),
).where(DatasetRoleAssignment.decision == DecisionStatus.APPROVED)

DATA_PRODUCTS_READ_BY_EVERYONE = select(
    literal(EVERYONE).label("identity"),
    literal(DATA_PRODUCT_READER_ROLE).label("role"),
    DataProduct.id.label("resource"),
).where(data_product_visible_to_everyone(DataProduct))

OUTPUT_PORTS_READ_BY_EVERYONE = select(
    literal(EVERYONE).label("identity"),
    literal(OUTPUT_PORT_READER_ROLE).label("role"),
    OutputPort.id.label("resource"),
).where(output_port_visible_to_everyone(OutputPort))

RESOURCE_ROLES_OF_GROUP_MEMBERS = select(
    GroupMembership.member_identity_id.label("identity"),
    GroupMembership.group_id.label("role"),
    literal(ANY_RESOURCE).label("resource"),
)

GLOBAL_ROLE_ASSIGNMENTS = select(
    GlobalRoleAssignment.identity_id.label("identity"),
    GlobalRoleAssignment.role_id.label("role"),
).where(GlobalRoleAssignment.decision == DecisionStatus.APPROVED)

GLOBAL_ROLES_OF_GROUP_MEMBERS = select(
    GroupMembership.member_identity_id.label("identity"),
    GroupMembership.group_id.label("role"),
)

SOURCES: Mapping[type[Rule], tuple[Select, ...]] = {
    Permission: (
        EVERYONE_ROLE_PERMISSIONS,
        ROLE_PERMISSIONS,
        READER_ROLE_PERMISSIONS,
    ),
    ResourceRole: (
        DATA_PRODUCT_ROLE_ASSIGNMENTS,
        OUTPUT_PORT_ROLE_ASSIGNMENTS,
        DATA_PRODUCTS_READ_BY_EVERYONE,
        OUTPUT_PORTS_READ_BY_EVERYONE,
        RESOURCE_ROLES_OF_GROUP_MEMBERS,
    ),
    GlobalRole: (
        GLOBAL_ROLE_ASSIGNMENTS,
        GLOBAL_ROLES_OF_GROUP_MEMBERS,
    ),
}

NAMED_IN: Mapping[type, tuple[tuple[type[Rule], str], ...]] = {
    Group: (
        (ResourceRole, "identity"),
        (ResourceRole, "role"),
        (GlobalRole, "identity"),
        (GlobalRole, "role"),
    ),
    Identity: ((ResourceRole, "identity"), (GlobalRole, "identity")),
    Role: ((Permission, "role"),),
    DataProduct: ((ResourceRole, "resource"),),
    OutputPort: ((ResourceRole, "resource"),),
}


def all_rules(db: Session) -> set[Rule]:
    return {
        kind(*row)
        for kind, queries in SOURCES.items()
        for query in queries
        for row in db.execute(query, execution_options=UNFILTERED).tuples()
    }


def rules_in(db: Session, filters: Sequence[Filter]) -> set[Rule]:
    rules: set[Rule] = set()
    for kind, queries in SOURCES.items():
        if not (mine := [f for f in filters if f.kind is kind]):
            continue
        for query in queries:
            rows = query.subquery()
            where = or_(*(_equals(rows.c[f.field], f.value) for f in mine))
            result = db.execute(select(rows).where(where), execution_options=UNFILTERED)
            rules |= {kind(*row) for row in result.tuples()}
    return rules


def filters_naming(model: NamedModel, *ids: UUID) -> list[Filter]:
    named = next(fields for m in model.__mro__ if (fields := NAMED_IN.get(m)))
    filters = [Filter(kind, field, str(id_)) for id_ in ids for kind, field in named]
    if ids and issubclass(model, Role):
        filters.append(Filter(Permission, "role", EVERYONE))
    return filters


def _equals(column: ColumnElement[Any], value: str) -> ColumnElement[bool]:
    if not isinstance(column.type, Uuid):
        return column == value
    try:
        return column == UUID(value)
    except ValueError:
        return false()
