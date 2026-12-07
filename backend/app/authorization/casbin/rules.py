from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any, ClassVar, NamedTuple, Self
from uuid import UUID

from sqlalchemy import ColumnElement, Uuid, and_, false, true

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

    def condition(self, columns: Sequence[ColumnElement[Any]]) -> ColumnElement[bool]:
        """Whether the rule whose fields are in `columns`, in its kind's order, is in
        this scope."""
        return and_(true(), *(_equals(columns[i], v) for i, v in self._positions))

    @classmethod
    def matching_any(cls, scopes: Iterable[Self]) -> Callable[[Sequence[str]], bool]:
        """Whether a rule's values match any of the scopes: one set lookup per set of
        named fields, however many scopes name them."""
        wanted: dict[tuple[int, ...], set[tuple[str, ...]]] = defaultdict(set)
        for scope in scopes:
            positions, values = zip(*scope._positions) if scope.fields else ((), ())
            wanted[positions].add(values)
        return lambda rule: any(
            tuple(rule[i] for i in positions) in values
            for positions, values in wanted.items()
        )

    @cached_property
    def _positions(self) -> list[tuple[int, str]]:
        return sorted((self.kind._fields.index(f), v) for f, v in self.fields.items())


def _equals(column: ColumnElement[Any], value: str) -> ColumnElement[bool]:
    if not isinstance(column.type, Uuid):
        return column == value
    # Scope values are strings, and "*" (everyone, any resource) is never a UUID.
    try:
        return column == UUID(value)
    except ValueError:
        return false()
