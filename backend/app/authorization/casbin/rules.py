from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, NamedTuple, Protocol
from uuid import UUID

from casbin.model import Model

ID = str | UUID

MODEL_PATH = str(Path(__file__).parent / "rbac_model.conf")
EVERYONE = "*"
ANY_RESOURCE = "*"
ANY_DOMAIN = "*"


class _TypedRule(tuple):
    """Rules of different kinds with the same values, like `g` and `g2` group memberships, differ."""

    __slots__ = ()
    ptype: ClassVar[str]

    def __eq__(self, other: object) -> bool:
        return type(self) is type(other) and super().__eq__(other)

    def __ne__(self, other: object) -> bool:
        return not self == other

    def __hash__(self) -> int:
        return hash((self.ptype, *self))


class _Permission(NamedTuple):
    role: ID
    action: int


class Permission(_TypedRule, _Permission):
    __slots__ = ()
    ptype: ClassVar[str] = "p"


class _ResourceRole(NamedTuple):
    identity: ID
    role: ID
    resource: ID


class ResourceRole(_TypedRule, _ResourceRole):
    __slots__ = ()
    ptype: ClassVar[str] = "g"


class _DomainRole(NamedTuple):
    identity: ID
    role: ID
    domain: ID


class DomainRole(_TypedRule, _DomainRole):
    __slots__ = ()
    ptype: ClassVar[str] = "g2"


class _GlobalRole(NamedTuple):
    identity: ID
    role: ID


class GlobalRole(_TypedRule, _GlobalRole):
    __slots__ = ()
    ptype: ClassVar[str] = "g3"


Rule = Permission | ResourceRole | DomainRole | GlobalRole


@dataclass(frozen=True)
class RuleField:
    kind: type[Rule]
    field: str

    def __post_init__(self) -> None:
        if self.field not in self.kind._fields:
            raise ValueError(f"{self.kind.__name__} has no field {self.field!r}")

    @property
    def ptype(self) -> str:
        return self.kind.ptype

    @property
    def position(self) -> int:
        return self.kind._fields.index(self.field)


@dataclass(frozen=True)
class RuleFilter(RuleField):
    value: str


def by_field(filters: Iterable[RuleFilter]) -> dict[RuleField, list[str]]:
    grouped: defaultdict[RuleField, list[str]] = defaultdict(list)
    for f in dict.fromkeys(filters):
        grouped[RuleField(f.kind, f.field)].append(f.value)
    return grouped


class PolicyStore(Protocol):
    def add_policies(self, sec: str, ptype: str, rules: list[list[str]]) -> object: ...


def add_rules(store: PolicyStore, rules: Iterable[Rule]) -> None:
    by_ptype: defaultdict[str, list[list[str]]] = defaultdict(list)
    for rule in rules:
        by_ptype[rule.ptype].append([str(value) for value in rule])
    for ptype, values in by_ptype.items():
        store.add_policies(_section_of(ptype), ptype, values)


def _section_of(ptype: str) -> str:
    return ptype[0]


def new_model() -> Model:
    model = Model()
    model.load_model(MODEL_PATH)
    return model
