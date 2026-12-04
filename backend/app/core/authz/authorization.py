from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import (
    Callable,
    Iterable,
    Sequence,
)
from uuid import UUID

import sqlalchemy_adapter
from cachetools import Cache, TTLCache, cachedmethod
from casbin import SyncedEnforcer, util
from casbin_sqlalchemy_adapter import CasbinRule
from fastapi import HTTPException, Request, status
from opentelemetry import trace
from sqlalchemy import ColumnElement, and_, create_engine, delete, or_
from sqlalchemy.orm import Session

from app.authorization.admin.elevations import AdminElevations
from app.core.auth.auth import AuthenticatedUser
from app.database import database
from app.database.deps import DbSession
from app.database.visibility import is_member_of_consuming_data_product
from app.settings import settings
from app.utils.singleton import Singleton

from .actions import AuthorizationAction
from .resolvers import SubjectResolver
from .rules import ID, Rule, RuleScope

tracer = trace.get_tracer(__name__)

_Row = tuple[str, ...]


class Authorization:
    def __init__(self, db: Session) -> None:
        self.db = db

    @classmethod
    def enforce(
        cls,
        action: AuthorizationAction,
        resolver: type[SubjectResolver],
        *,
        object_id: str = "id",
    ) -> "Enforcement":
        return Enforcement(action, resolver, object_id)

    def has_access(
        self,
        *,
        sub: str,
        dom: str,
        obj: str,
        act: AuthorizationAction,
        parent: str = "*",
    ) -> bool:
        if CasbinPolicies().allows(sub=sub, dom=dom, obj=obj, act=act, parent=parent):
            return True
        try:
            user_id = UUID(sub)
        except ValueError:
            return False
        if act == AuthorizationAction.GLOBAL__BECOME_ADMIN:
            return False
        if AdminElevations(self.db).is_admin(user_id):
            return True
        if act != AuthorizationAction.HIDDEN__OUTPUT_PORT__READ:
            return False
        try:
            output_port_id = UUID(obj)
        except ValueError:
            return False
        return is_member_of_consuming_data_product(self.db, output_port_id, user_id)


class CasbinPolicies(metaclass=Singleton):
    def __init__(self) -> None:
        engine = create_engine(database.get_url())
        database.apply_auth(engine)
        self._adapter = sqlalchemy_adapter.Adapter(engine)
        self._enforcer: SyncedEnforcer = self._initialize(self._adapter)
        self._cache: Cache = TTLCache(
            maxsize=settings.AUTHORIZER_CACHE_SIZE,
            ttl=settings.AUTHORIZER_AUTOLOAD_INTERVAL,
        )

    @classmethod
    def _initialize(cls, adapter: sqlalchemy_adapter.Adapter) -> SyncedEnforcer:
        model_location = Path(__file__).parent / "rbac_model.conf"
        enforcer = cls._construct_enforcer(str(model_location), adapter)
        enforcer.load_policy()
        return enforcer

    @staticmethod
    def _construct_enforcer(
        model: str, adapter: sqlalchemy_adapter.Adapter
    ) -> SyncedEnforcer:
        """Initializes the casbin table in the DB and constructs the enforcer."""
        enforcer = SyncedEnforcer(model, adapter)
        # Used to allow g(user, group, *) rules so users inherit group permissions
        enforcer.add_named_domain_matching_func("g", util.key_match)
        # replace_all and replace_matching write the table themselves, in one transaction
        enforcer.enable_auto_save(False)
        if settings.AUTHORIZER_AUTOLOAD_ENABLED:
            enforcer.start_auto_load_policy(settings.AUTHORIZER_AUTOLOAD_INTERVAL)
        return enforcer

    @classmethod
    def deregister(cls):
        """Releases the enforcer from the singleton. Useful during testing."""
        Singleton.deregister(cls)

    @cachedmethod(lambda self: self._cache)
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

    def _after_update(self) -> None:
        """The cache should be purged when the casbin database is altered,
        otherwise we risk returning stale results.
        """
        self._cache.clear()

    def has_resource_role(self, *, user_id: ID, role_id: ID, resource_id: ID) -> bool:
        """Determines whether this resource role is assigned to the chosen user."""
        enforcer: SyncedEnforcer = self._enforcer
        return enforcer.has_named_grouping_policy(
            "g", str(user_id), str(role_id), str(resource_id)
        )

    def replace_all(self, rules: Iterable[Rule]) -> tuple[int, int]:
        enforcer: SyncedEnforcer = self._enforcer
        model = enforcer.get_model()
        rows: dict[str, set[_Row]] = {
            ptype: set() for sec in ("p", "g") for ptype in model[sec]
        }
        for rule in rules:
            rows[rule.ptype].add(tuple(str(value) for value in rule))
        enforcer.stop_auto_load_policy()
        # Per-rule link updates are slow, and build_role_links() below redoes them
        enforcer.enable_auto_build_role_links(False)
        try:
            added = removed = 0
            for ptype, desired in rows.items():
                ptype_added, ptype_removed = self._replace(ptype, desired)
                added += ptype_added
                removed += ptype_removed
            enforcer.build_role_links()  # Reconstructs the user → group → role graph to avoid stale user → group relationships
            enforcer.save_policy()
        except BaseException:
            enforcer.enable_auto_build_role_links(True)
            enforcer.load_policy()  # The table is unchanged on failure, so memory goes back to it
            raise
        finally:
            enforcer.enable_auto_build_role_links(True)
            self._cache.clear()
            if settings.AUTHORIZER_AUTOLOAD_ENABLED:
                enforcer.start_auto_load_policy(settings.AUTHORIZER_AUTOLOAD_INTERVAL)
        return added, removed

    def replace_matching(
        self, scopes: Iterable[RuleScope], rules: Iterable[Rule]
    ) -> None:
        """Replaces the stored rules the scopes match.

        Works on the table, not this replica's copy, which can miss rules other
        replicas wrote, and in one transaction, so a reader never sees half of it.
        Then makes the same change to this replica's copy; others pick it up when
        they next reload.
        """
        scopes, rules = list(scopes), list(rules)
        matches: dict[str, list[ColumnElement[bool]]] = defaultdict(list)
        for scope in scopes:
            matches[scope.kind.ptype].append(
                and_(
                    *(
                        getattr(CasbinRule, f"v{i}") == v
                        for i, v in scope.by_index().items()
                    )
                )
            )
        with self._adapter.session_local() as session, session.begin():
            for ptype, match in matches.items():
                session.execute(
                    delete(CasbinRule).where(CasbinRule.ptype == ptype, or_(*match))
                )
            session.add_all(
                CasbinRule(
                    ptype=rule.ptype,
                    **{f"v{i}": str(v) for i, v in enumerate(rule)},
                )
                for rule in rules
            )
        for scope in scopes:
            remove, _ = self._writes(scope.kind.ptype)
            values = scope.by_index()
            fields = (values.get(i, "") for i in range(max(values) + 1))
            remove(scope.kind.ptype, 0, *fields)
        for rule in rules:
            _, add = self._writes(rule.ptype)
            add(rule.ptype, *map(str, rule))
        self._after_update()

    def _writes(
        self, ptype: str
    ) -> tuple[Callable[..., object], Callable[..., object]]:
        """The enforcer's remove-matching and add methods for this ptype."""
        enforcer: SyncedEnforcer = self._enforcer
        if ptype in enforcer.get_model()["g"]:
            return (
                enforcer.remove_filtered_named_grouping_policy,
                enforcer.add_named_grouping_policy,
            )
        return enforcer.remove_filtered_named_policy, enforcer.add_named_policy

    def _replace(self, ptype: str, desired: set[_Row]) -> tuple[int, int]:
        enforcer: SyncedEnforcer = self._enforcer
        if ptype in enforcer.get_model()["g"]:
            rules = enforcer.get_named_grouping_policy(ptype)
            remove = enforcer.remove_named_grouping_policies
            add = enforcer.add_named_grouping_policies
        else:
            rules = enforcer.get_named_policy(ptype)
            remove = enforcer.remove_named_policies
            add = enforcer.add_named_policies
        # Casbin matches rules by ==, and other writers store tuples, so remove the stored objects
        current: dict[_Row, Sequence[str]] = {}
        duplicates = []
        for rule in rules:
            if tuple(rule) in current:
                duplicates.append(rule)
            else:
                current[tuple(rule)] = rule
        for rule in duplicates:
            remove(ptype, [rule])  # Returns False while another copy remains
        stale = [current[row] for row in current.keys() - desired]
        missing = [list(row) for row in desired - current.keys()]
        if stale and not remove(ptype, stale):
            raise RuntimeError(f"Casbin refused to remove stale {ptype} rules")
        if missing and not add(ptype, missing):
            raise RuntimeError(f"Casbin refused to add missing {ptype} rules")
        return len(missing), len(stale) + len(duplicates)

    def has_global_role(self, *, user_id: ID, role_id: ID) -> bool:
        """Determines whether this global role is assigned to the chosen user."""
        enforcer: SyncedEnforcer = self._enforcer
        return enforcer.has_named_grouping_policy("g3", str(user_id), str(role_id))


@dataclass(frozen=True)
class Enforcement:
    action: AuthorizationAction
    resolver: type[SubjectResolver]
    object_id: str

    async def __call__(
        self,
        request: Request,
        user: AuthenticatedUser,
        db: DbSession,
    ) -> None:
        context = await self.resolver.resolve_context(request, self.object_id, db)

        if not Authorization(db).has_access(
            sub=str(user.id),
            dom=context.domain_id,
            obj=context.object_id,
            parent=context.parent_id,
            act=self.action,
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to perform this action",
            )
