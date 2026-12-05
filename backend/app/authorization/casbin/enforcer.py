from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING, Callable, Iterable, NamedTuple

from cachetools import Cache, TTLCache, cachedmethod
from cachetools.keys import methodkey
from casbin import SyncedEnforcer, util
from opentelemetry import trace
from sqlalchemy import create_engine

from app.database import database
from app.settings import settings
from app.utils.singleton import Singleton

from .rules import RuleScope
from .table import CasbinRuleTable
from .watchers import watcher_from_settings

if TYPE_CHECKING:
    from app.core.authz.actions import AuthorizationAction

tracer = trace.get_tracer(__name__)


class CasbinEnforcer(metaclass=Singleton):
    def __init__(self) -> None:
        engine = create_engine(database.get_url())
        database.apply_auth(engine)
        self._table = CasbinRuleTable(engine)
        self._enforcer: SyncedEnforcer = self._initialize(self._table)
        self._refreshing = Lock()
        self._cache_lock = Lock()
        self._generation = 0
        self._cache: Cache = TTLCache(
            maxsize=settings.AUTHORIZER_CACHE_SIZE,
            ttl=settings.AUTHORIZER_AUTOLOAD_INTERVAL,
        )
        if watcher := watcher_from_settings():
            watcher.set_update_callback(self.reload)

    @classmethod
    def _initialize(cls, adapter: CasbinRuleTable) -> SyncedEnforcer:
        model_location = Path(__file__).parent / "rbac_model.conf"
        enforcer = cls._construct_enforcer(str(model_location), adapter)
        enforcer.load_policy()
        return enforcer

    @staticmethod
    def _construct_enforcer(model: str, adapter: CasbinRuleTable) -> SyncedEnforcer:
        enforcer = SyncedEnforcer(model, adapter)
        # Used to allow g(user, group, *) rules so users inherit group permissions
        enforcer.add_named_domain_matching_func("g", util.key_match)
        enforcer.enable_auto_save(False)
        return enforcer

    # The generation in the key stops an answer computed before a refresh from being
    # cached after it.
    @cachedmethod(
        lambda self: self._cache,
        key=lambda self, **kwargs: (self._generation, *methodkey(self, **kwargs)),
        lock=lambda self: self._cache_lock,
    )
    def allows(
        self,
        *,
        sub: str,
        dom: str,
        obj: str,
        act: AuthorizationAction,
        parent: str = "*",
    ) -> bool:
        """Casbin alone: misses consumer access, so ask through Authorization(db).has_access."""
        with tracer.start_as_current_span("casbin_allows"):
            enforcer: SyncedEnforcer = self._enforcer
            return enforcer.enforce(sub, dom, obj, parent, str(act))

    def reload(self) -> None:
        """Makes all of this replica's rules equal to the table's."""
        with self._refreshing:
            self._enforcer.load_policy()
            self._forget_answers()

    def refresh(self, scopes: Iterable[RuleScope]) -> None:
        """Makes this replica's rules that the scopes match equal to the table's."""
        scopes = list(scopes)
        enforcer: SyncedEnforcer = self._enforcer
        with self._refreshing:
            stored = self._table.stored(scopes)
            held: set[tuple[str, ...]] = set()
            for kind in {scope.kind for scope in scopes}:
                of_kind = [scope for scope in scopes if scope.kind is kind]
                held |= {
                    (kind.ptype, *rule)
                    for rule in _policy_calls(enforcer, kind.ptype).all(kind.ptype)
                    if any(scope.matches(rule) for scope in of_kind)
                }
            for ptype, *rule in held - stored:
                _policy_calls(enforcer, ptype).remove(ptype, *rule)
            for ptype, *rule in stored - held:
                _policy_calls(enforcer, ptype).add(ptype, *rule)
            self._forget_answers()

    def _forget_answers(self) -> None:
        with self._cache_lock:
            self._generation += 1
            self._cache.clear()


class _PolicyCalls(NamedTuple):
    all: Callable[[str], list[list[str]]]
    remove: Callable[..., bool]
    add: Callable[..., bool]


def _policy_calls(enforcer: SyncedEnforcer, ptype: str) -> _PolicyCalls:
    # Casbin names the ptypes of grouping rules g, g2, ...
    if ptype.startswith("g"):
        return _PolicyCalls(
            enforcer.get_named_grouping_policy,
            enforcer.remove_named_grouping_policy,
            enforcer.add_named_grouping_policy,
        )
    return _PolicyCalls(
        enforcer.get_named_policy,
        enforcer.remove_named_policy,
        enforcer.add_named_policy,
    )
