from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import ClassVar, NamedTuple, Self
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


@dataclass(frozen=True)
class RuleScope:
    """The rules of one kind whose named fields hold the given values."""

    kind: type[Rule]
    fields: Mapping[str, str] = field(default_factory=dict)

    @classmethod
    def of(cls, rule: Rule) -> Self:
        return cls(type(rule), dict(zip(rule._fields, map(str, rule))))

    def __post_init__(self) -> None:
        if unknown := self.fields.keys() - self.kind._fields:
            raise ValueError(f"{self.kind.__name__} has no fields {sorted(unknown)}")

    def matches(self, values: Sequence[str]) -> bool:
        return all(values[i] == v for i, v in self._positions)

    @cached_property
    def _positions(self) -> list[tuple[int, str]]:
        return [(self.kind._fields.index(f), v) for f, v in self.fields.items()]
