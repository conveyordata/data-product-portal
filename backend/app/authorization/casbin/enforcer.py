from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING, Callable, Iterable, NamedTuple

from cachetools import Cache, TTLCache, cachedmethod
from cachetools.keys import methodkey
from casbin import SyncedEnforcer, util
from casbin.model import Model
from opentelemetry import trace
from sqlalchemy import create_engine
from sqlalchemy_adapter.adapter import Filter as AdapterFilter  # noqa: TID251

from app.database import database
from app.settings import settings
from app.utils.singleton import Singleton

from .adapter import BatchingAdapter
from .rules import RuleFilter

if TYPE_CHECKING:
    from app.core.authz.actions import AuthorizationAction

tracer = trace.get_tracer(__name__)

# Casbin finds each rule it adds or removes by scanning all rules of its kind, so past
# this many changes, loading the whole table is faster.
_MAX_CHANGES_APPLIED = 1000
MODEL_PATH = str(Path(__file__).parent / "rbac_model.conf")


def new_model() -> Model:
    model = Model()
    model.load_model(MODEL_PATH)
    return model


class CasbinEnforcer(metaclass=Singleton):
    def __init__(self) -> None:
        engine = create_engine(database.get_url())
        database.apply_auth(engine)
        self.adapter = BatchingAdapter(engine)
        self._enforcer: SyncedEnforcer = self._initialize(self.adapter)
        self._refreshing = Lock()
        self._cache_lock = Lock()
        self._generation = 0
        self._cache: Cache = TTLCache(
            maxsize=settings.AUTHORIZER_CACHE_SIZE,
            ttl=settings.AUTHORIZER_AUTOLOAD_INTERVAL,
        )

    @cachedmethod(
        lambda self: self._cache,
        key=lambda self, **kwargs: self._answer_key(**kwargs),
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

    def refresh(self, filters: Iterable[RuleFilter]) -> None:
        filters = set(filters)
        enforcer: SyncedEnforcer = self._enforcer
        with self._refreshing:
            stored = self._stored(filters)
            held = {
                (f.kind.ptype, *rule)
                for f in filters
                for rule in _policy_calls(enforcer, f.kind.ptype).filtered(
                    f.kind.ptype, f.position, f.value
                )
            }
            stale, missing = held - stored, stored - held
            if len(stale) + len(missing) > _MAX_CHANGES_APPLIED:
                enforcer.load_policy()
            else:
                for ptype, *rule in stale:
                    _policy_calls(enforcer, ptype).remove(ptype, *rule)
                for ptype, *rule in missing:
                    _policy_calls(enforcer, ptype).add(ptype, *rule)
            self._forget_answers()

    def _stored(self, filters: Iterable[RuleFilter]) -> set[tuple[str, ...]]:
        stored: set[tuple[str, ...]] = set()
        for f in filters:
            model = new_model()
            self.adapter.load_filtered_policy(model, _stored_filter(f))
            stored |= {
                (f.kind.ptype, *rule)
                for rule in model.get_policy(f.section, f.kind.ptype)
            }
        return stored

    @classmethod
    def _initialize(cls, adapter: BatchingAdapter) -> SyncedEnforcer:
        enforcer = cls._construct_enforcer(MODEL_PATH, adapter)
        enforcer.load_policy()
        return enforcer

    @staticmethod
    def _construct_enforcer(model: str, adapter: BatchingAdapter) -> SyncedEnforcer:
        enforcer = SyncedEnforcer(model, adapter)
        # Used to allow g(user, group, *) rules so users inherit group permissions
        enforcer.add_named_domain_matching_func("g", util.key_match)
        enforcer.enable_auto_save(False)
        if settings.AUTHORIZER_AUTOLOAD_ENABLED:
            enforcer.start_auto_load_policy(settings.AUTHORIZER_AUTOLOAD_INTERVAL)
        return enforcer

    def _answer_key(self, **question: object) -> tuple[object, ...]:
        return self._generation, *methodkey(self, **question)

    def _forget_answers(self) -> None:
        with self._cache_lock:
            self._generation += 1
            self._cache.clear()


def _stored_filter(f: RuleFilter) -> AdapterFilter:
    stored = AdapterFilter()
    stored.ptype = [f.kind.ptype]
    setattr(stored, f"v{f.position}", [f.value])
    return stored


class _PolicyCalls(NamedTuple):
    filtered: Callable[..., list[list[str]]]
    remove: Callable[..., bool]
    add: Callable[..., bool]


def _policy_calls(enforcer: SyncedEnforcer, ptype: str) -> _PolicyCalls:
    # Casbin names the ptypes of grouping rules g, g2, ...
    if ptype.startswith("g"):
        return _PolicyCalls(
            enforcer.get_filtered_named_grouping_policy,
            enforcer.remove_named_grouping_policy,
            enforcer.add_named_grouping_policy,
        )
    return _PolicyCalls(
        enforcer.get_filtered_named_policy,
        enforcer.remove_named_policy,
        enforcer.add_named_policy,
    )
