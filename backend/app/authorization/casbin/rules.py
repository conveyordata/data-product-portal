from typing import ClassVar, NamedTuple
from uuid import UUID

ID = str | UUID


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


class Filter(NamedTuple):
    kind: type[Rule]
    field: str
    value: str

    @property
    def section(self) -> str:
        return self.kind.ptype[0]

    @property
    def position(self) -> int:
        return self.kind._fields.index(self.field)


def casbin_values(rule: Rule) -> list[str]:
    return [str(value) for value in rule]
