from dataclasses import dataclass
from typing import ClassVar, NamedTuple
from uuid import UUID

from .actions import AuthorizationAction

ID = str | UUID
EVERYONE = "*"
ANY_RESOURCE = "*"
DATA_PRODUCT_READER_ROLE = "/role/data-product-reader"
OUTPUT_PORT_READER_ROLE = "/role/output-port-reader"


class _Permission(NamedTuple):
    role: ID
    action: int


class Permission(_Permission):
    __slots__ = ()
    ptype: ClassVar[str] = "p"


class _ResourceRole(NamedTuple):
    identity: ID
    role: ID
    resource: ID


class ResourceRole(_ResourceRole):
    __slots__ = ()
    ptype: ClassVar[str] = "g"


class _GlobalRole(NamedTuple):
    identity: ID
    role: ID


class GlobalRole(_GlobalRole):
    __slots__ = ()
    ptype: ClassVar[str] = "g3"


Rule = Permission | ResourceRole | GlobalRole


@dataclass(frozen=True)
class RuleScope:
    """The rules of one kind whose named fields hold the given values."""

    kind: type[Rule]
    values: tuple[tuple[str, str], ...]

    def by_index(self) -> dict[int, str]:
        return {self.kind._fields.index(f): v for f, v in self.values}


READER_PERMISSIONS = (
    Permission(
        DATA_PRODUCT_READER_ROLE, AuthorizationAction.HIDDEN__DATA_PRODUCT__READ
    ),
    Permission(OUTPUT_PORT_READER_ROLE, AuthorizationAction.HIDDEN__OUTPUT_PORT__READ),
)
