from collections import defaultdict
from collections.abc import Callable

from casbin.rbac import RoleManager


class OverlayDomainManager(RoleManager):
    """Casbin's DomainManager without its per-domain copies.

    DomainManager builds and caches a role graph for every domain it is asked about, holding
    that domain's links plus those of every pattern domain that matches it. With `g(user, group, *)`
    memberships, each Data Product or Output Port checked then holds a copy of all memberships.
    This keeps one graph per stored domain and walks a domain's graph and its matching pattern
    domains' graphs together.
    """

    def __init__(self, max_hierarchy_level: int = 10) -> None:
        self.max_hierarchy_level = max_hierarchy_level
        self.domain_matching_func: Callable[[str, str], bool] | None = None
        self.clear()

    def clear(self) -> None:
        self._roles: defaultdict[str, defaultdict[str, set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )
        self._users: defaultdict[str, defaultdict[str, set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )
        self._matching: dict[str, tuple[str, ...]] = {}

    def add_matching_func(self, fn: Callable[[str, str], bool] | None) -> None:
        if fn is not None:
            raise NotImplementedError("role name patterns are not supported")

    def add_domain_matching_func(self, fn: Callable[[str, str], bool] | None) -> None:
        self.domain_matching_func = fn
        self._matching = {}

    def add_link(self, name1: str, name2: str, *domain: str) -> None:
        dom = _domain(domain)
        if dom not in self._roles:
            self._matching = {}
        self._roles[dom][name1].add(name2)
        self._users[dom][name2].add(name1)

    def delete_link(self, name1: str, name2: str, *domain: str) -> None:
        dom = _domain(domain)
        if dom not in self._roles or name2 not in self._roles[dom].get(name1, ()):
            raise RuntimeError(
                f"error: link between {name1} and {name2} does not exist"
            )
        _discard(self._roles, dom, name1, name2)
        _discard(self._users, dom, name2, name1)
        if dom not in self._roles:
            self._matching = {}

    def has_link(self, name1: str, name2: str, *domain: str) -> bool:
        graphs = self._graphs(self._roles, domain)
        frontier, seen = {name1}, {name1}
        for _ in range(self.max_hierarchy_level - 1):
            if name2 in frontier:
                return True
            frontier = {
                r for n in frontier for g in graphs for r in g.get(n, ())
            } - seen
            if not frontier:
                return False
            seen |= frontier
        return name2 in frontier

    def get_roles(self, name: str, *domain: str) -> list[str]:
        return list(
            {r for g in self._graphs(self._roles, domain) for r in g.get(name, ())}
        )

    def get_users(self, name: str, *domain: str) -> list[str]:
        return list(
            {u for g in self._graphs(self._users, domain) for u in g.get(name, ())}
        )

    def print_roles(self) -> None:
        pass

    def _graphs(
        self,
        links: defaultdict[str, defaultdict[str, set[str]]],
        domain: tuple[str, ...],
    ) -> list[dict[str, set[str]]]:
        return [links[d] for d in self._domains_matching(_domain(domain)) if d in links]

    def _domains_matching(self, dom: str) -> tuple[str, ...]:
        if dom not in self._matching:
            fn = self.domain_matching_func
            self._matching[dom] = (dom,) + tuple(
                d
                for d in self._roles
                if d != dom and fn is not None and _matches(fn, dom, d)
            )
        return self._matching[dom]


def _domain(domain: tuple[str, ...]) -> str:
    if len(domain) > 1:
        raise RuntimeError("error: domain should be 1 parameter")
    return domain[0] if domain else ""


def _discard(
    links: defaultdict[str, defaultdict[str, set[str]]], dom: str, key: str, value: str
) -> None:
    links[dom][key].discard(value)
    if not links[dom][key]:
        del links[dom][key]
    if not links[dom]:
        del links[dom]


def _matches(fn: Callable[[str, str], bool], key: str, pattern: str) -> bool:
    try:
        return fn(key, pattern)
    except Exception:
        return False
