import itertools
import random

import pytest
from casbin import persist, util
from casbin.model import Model
from casbin.rbac.default_role_manager import DomainManager

from app.authorization.casbin.enforcer import CasbinEnforcer  # noqa: TID251
from app.authorization.casbin.role_manager import OverlayDomainManager
from app.authorization.casbin.rules import MODEL_PATH
from app.settings import settings

NAMES = [f"n{i}" for i in range(12)]
DOMAINS = ["*", "a", "b", "c", "d"]


@pytest.mark.parametrize("seed", range(20))
def test_has_link__matches_the_links(seed: int) -> None:
    rng = random.Random(seed)
    overlay = OverlayDomainManager(10)
    overlay.add_domain_matching_func(util.key_match)
    links: list[tuple[str, str, str]] = []
    for _ in range(300):
        if links and rng.random() < 0.3:
            overlay.delete_link(*links.pop(rng.randrange(len(links))))
        else:
            link = (rng.choice(NAMES), rng.choice(NAMES), rng.choice(DOMAINS))
            if link not in links:
                links.append(link)
                overlay.add_link(*link)
        name1, name2, dom = (
            rng.choice(NAMES),
            rng.choice(NAMES),
            rng.choice(DOMAINS + ["e"]),
        )
        in_dom = [(u, r) for u, r, d in links if util.key_match(dom, d)]
        assert overlay.has_link(name1, name2, dom) == _reachable(in_dom, name1, name2)
        assert sorted(overlay.get_roles(name1, dom)) == sorted(
            {r for u, r in in_dom if u == name1}
        )
        assert sorted(overlay.get_users(name2, dom)) == sorted(
            {u for u, r in in_dom if r == name2}
        )


def test_has_link__respects_max_hierarchy_level() -> None:
    chain = [f"r{i}" for i in range(12)]
    casbin_rm, overlay = DomainManager(10), OverlayDomainManager(10)
    for rm in (casbin_rm, overlay):
        for a, b in zip(chain, chain[1:], strict=False):
            rm.add_link(a, b, "x")
    for target in chain:
        assert overlay.has_link("r0", target, "x") == casbin_rm.has_link(
            "r0", target, "x"
        )


def test_delete_link__unknown_link_raises() -> None:
    with pytest.raises(RuntimeError):
        OverlayDomainManager().delete_link("a", "b", "x")


def _reachable(links: list[tuple[str, str]], start: str, target: str) -> bool:
    seen, todo = {start}, [start]
    while todo:
        name = todo.pop()
        for u, r in links:
            if u == name and r not in seen:
                seen.add(r)
                todo.append(r)
    return target in seen


@pytest.mark.parametrize("seed", range(10))
def test_has_link__matches_a_fresh_casbin_domain_manager(seed: int) -> None:
    rng = random.Random(seed)
    links = {
        (rng.choice(NAMES), rng.choice(NAMES), rng.choice(DOMAINS)) for _ in range(60)
    }
    casbin_rm, overlay = DomainManager(10), OverlayDomainManager(10)
    casbin_rm.add_matching_func(None)
    for rm in (casbin_rm, overlay):
        rm.add_domain_matching_func(util.key_match)
        for link in links:
            rm.add_link(*link)
    for name1, name2, dom in itertools.product(NAMES, NAMES, DOMAINS + ["e"]):
        assert overlay.has_link(name1, name2, dom) == casbin_rm.has_link(
            name1, name2, dom
        )


class _Rules(persist.Adapter):
    def __init__(self, lines: list[str]) -> None:
        self.lines = lines

    def load_policy(self, model: Model) -> None:
        for line in self.lines:
            persist.load_policy_line(line, model)


def test_construct_enforcer__uses_overlay_domain_manager(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "AUTHORIZER_AUTOLOAD_ENABLED", False)
    adapter = _Rules(["p, role, 1", "g, user, group, *", "g, group, role, dp"])
    enforcer = CasbinEnforcer._construct_enforcer(MODEL_PATH, adapter)  # type: ignore[arg-type]

    def check() -> None:
        assert isinstance(enforcer.get_model()["g"]["g"].rm, OverlayDomainManager)
        assert isinstance(enforcer.get_model()["g"]["g2"].rm, OverlayDomainManager)
        assert enforcer.enforce("user", "*", "dp", "*", "1")
        assert not enforcer.enforce("user", "*", "other", "*", "1")
        assert not enforcer.enforce("user", "*", "dp", "*", "2")

    enforcer.load_policy()
    check()
    enforcer.load_policy()
    check()
    enforcer.add_named_grouping_policy("g", "user", "role", "other")
    assert enforcer.enforce("user", "*", "other", "*", "1")
    enforcer.remove_named_grouping_policy("g", "user", "role", "other")
    check()
