from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar, NamedTuple, Protocol
from uuid import UUID

from casbin.model import Model

ID = str | UUID

MODEL_PATH = str(Path(__file__).parent / "rbac_model.conf")
EVERYONE = "*"
ANY_RESOURCE = "*"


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


class RuleField(NamedTuple):
    kind: type[Rule]
    field: str

    def equal_to(self, value: str) -> RuleFilter:
        return RuleFilter(self.kind, self.field, value)


class RuleFilter(NamedTuple):
    kind: type[Rule]
    field: str
    value: str

    @property
    def ptype(self) -> str:
        return self.kind.ptype

    @property
    def section(self) -> str:
        return section_of(self.ptype)

    @property
    def position(self) -> int:
        return self.kind._fields.index(self.field)


class PolicyStore(Protocol):
    def add_policies(self, sec: str, ptype: str, rules: list[list[str]]) -> object: ...


def add_rules(store: PolicyStore, rules: Iterable[Rule]) -> None:
    by_ptype: defaultdict[str, list[list[str]]] = defaultdict(list)
    for rule in rules:
        by_ptype[rule.ptype].append([str(value) for value in rule])
    for ptype, values in by_ptype.items():
        store.add_policies(section_of(ptype), ptype, values)


def section_of(ptype: str) -> str:
    return ptype[0]


def new_model() -> Model:
    model = Model()
    model.load_model(MODEL_PATH)
    return model
