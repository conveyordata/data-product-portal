from threading import Lock
from typing import TYPE_CHECKING, Callable, Iterable, NamedTuple

from cachetools import Cache, TTLCache, cachedmethod
from casbin import SyncedEnforcer, util
from casbin.model import Model
from opentelemetry import trace
from sqlalchemy import create_engine

from app.database import database
from app.settings import settings
from app.utils.singleton import Singleton

from .adapter import RuleAdapter
from .role_manager import OverlayDomainManager
from .rules import MODEL_PATH, RuleFilter, by_field, new_model
from .watchers import watcher_from_settings

if TYPE_CHECKING:
    from app.core.authz.actions import AuthorizationAction

tracer = trace.get_tracer(__name__)

# Casbin finds each rule it adds or removes by scanning all rules of its kind, so past
# this many changes, loading the whole table is faster.
_MAX_CHANGES_APPLIED = 1000


class CasbinEnforcer(metaclass=Singleton):
    def __init__(self) -> None:
        engine = create_engine(
            database.get_url(),
            connect_args={
                "connect_timeout": settings.DB_CONNECT_TIMEOUT_SECONDS,
                "options": "-c jit=off",
            },
            pool_size=2,
            max_overflow=0,
            pool_timeout=settings.DB_POOL_TIMEOUT_SECONDS,
            pool_recycle=settings.DB_POOL_RECYCLE_SECONDS,
            pool_pre_ping=settings.DB_POOL_PRE_PING,
        )
        database.apply_auth(engine)
        self.adapter = RuleAdapter(engine)
        self._enforcer: SyncedEnforcer = self._initialize(self.adapter)
        self._refreshing = Lock()
        self._cache_lock = Lock()
        self._replace_cache()

        # Registering with Casbin would notify the watcher for every rule refresh() changes.
        self._watcher = watcher_from_settings()
        if self._watcher is not None:
            self._watcher.set_update_callback(self.reload)

    @cachedmethod(lambda self: self._cache, lock=lambda self: self._cache_lock)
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
            self._replace_cache()

    def rules(self) -> set[tuple[str, ...]]:
        return _rules_of(self._enforcer.get_model())

    def refresh(self, filters: Iterable[RuleFilter]) -> None:
        filters = list(filters)
        enforcer: SyncedEnforcer = self._enforcer
        with self._refreshing:
            held: set[tuple[str, ...]] = set()
            for field, values in by_field(filters).items():
                wanted = set(values)
                held |= {
                    (field.ptype, *rule)
                    for rule in _policy_calls(enforcer, field.ptype).all(field.ptype)
                    if rule[field.position] in wanted
                }
            stored = self._stored(filters)
            stale, missing = held - stored, stored - held
            if len(stale) + len(missing) > _MAX_CHANGES_APPLIED:
                enforcer.load_policy()
            else:
                for ptype, *rule in stale:
                    _policy_calls(enforcer, ptype).remove(ptype, *rule)
                for ptype, *rule in missing:
                    _policy_calls(enforcer, ptype).add(ptype, *rule)
            self._replace_cache()

    def _stored(self, filters: list[RuleFilter]) -> set[tuple[str, ...]]:
        model = new_model()
        self.adapter.load_rules(model, filters)
        return _rules_of(model)

    @classmethod
    def _initialize(cls, adapter: RuleAdapter) -> SyncedEnforcer:
        enforcer = cls._construct_enforcer(MODEL_PATH, adapter)
        enforcer.load_policy()
        return enforcer

    @staticmethod
    def _construct_enforcer(model: str, adapter: RuleAdapter) -> SyncedEnforcer:
        enforcer = SyncedEnforcer(model, adapter)
        for ptype in ("g", "g2"):
            # SyncedEnforcer has no set_named_role_manager; the policy loaded next builds its links.
            enforcer._e.set_named_role_manager(ptype, OverlayDomainManager())
            # Used to allow g(user, group, *) rules so users inherit group permissions
            enforcer.add_named_domain_matching_func(ptype, util.key_match)
        enforcer.enable_auto_save(False)
        return enforcer

    def _replace_cache(self) -> None:
        # Not clear(): allows() stores into the cache it read on entry, so stale answers land in the old one.
        self._cache: Cache = TTLCache(
            maxsize=settings.AUTHORIZER_CACHE_SIZE,
            ttl=settings.AUTHORIZER_AUTOLOAD_INTERVAL,
        )


def _rules_of(model: Model) -> set[tuple[str, ...]]:
    return {
        (ptype, *rule)
        for section in ("p", "g")
        for ptype in model[section]
        for rule in model[section][ptype].policy
    }


class _PolicyCalls(NamedTuple):
    all: Callable[..., list[list[str]]]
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
