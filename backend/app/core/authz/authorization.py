from collections import defaultdict
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path
from threading import Lock
from typing import (
    Iterable,
)
from uuid import UUID

import sqlalchemy_adapter
from cachetools import Cache, TTLCache, cachedmethod
from casbin import SyncedEnforcer, util
from fastapi import HTTPException, Request, status
from opentelemetry import trace
from sqlalchemy import (
    ColumnElement,
    and_,
    create_engine,
    delete,
    insert,
    or_,
    select,
    true,
)
from sqlalchemy.orm import Session
from sqlalchemy_adapter import CasbinRule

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
        self._refreshing = Lock()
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
        # CasbinSync writes the table inside the request's transaction; memory follows it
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

    @staticmethod
    def store(
        session: Session, scopes: Iterable[RuleScope], rules: Iterable[Rule]
    ) -> None:
        """Replaces the casbin_rule rows the scopes match, in `session`'s transaction."""
        table = CasbinRule.__table__
        by_ptype: dict[str, list[ColumnElement[bool]]] = defaultdict(list)
        for scope in scopes:
            by_ptype[scope.kind.ptype].append(_matching(scope))
        for ptype, matches in by_ptype.items():
            session.execute(delete(table).where(table.c.ptype == ptype, or_(*matches)))
        if rows := [
            {"ptype": rule.ptype, **dict(zip_longest(_VALUES, map(str, rule)))}
            for rule in rules
        ]:
            session.execute(insert(table), rows)

    def refresh(self, scopes: Iterable[RuleScope]) -> None:
        """Makes this replica's rules that the scopes match equal to the table's."""
        scopes = list(scopes)
        enforcer: SyncedEnforcer = self._enforcer
        groupings = enforcer.get_model()["g"]
        with self._refreshing:
            with self._adapter.session_local() as session:
                stored = {
                    _row(rule)
                    for rule in session.scalars(
                        select(CasbinRule).where(or_(*map(_matching, scopes)))
                    )
                }
            held: set[_Row] = set()
            for scope in scopes:
                ptype, by_index = scope.kind.ptype, scope.by_index()
                fields = [
                    by_index.get(i, "") for i in range(max(by_index, default=-1) + 1)
                ]
                get = (
                    enforcer.get_filtered_named_grouping_policy
                    if ptype in groupings
                    else enforcer.get_filtered_named_policy
                )
                held |= {(ptype, *rule) for rule in get(ptype, 0, *fields)}
            for ptype, *rule in held - stored:
                if ptype in groupings:
                    enforcer.remove_named_grouping_policy(ptype, *rule)
                else:
                    enforcer.remove_named_policy(ptype, *rule)
            for ptype, *rule in stored - held:
                if ptype in groupings:
                    enforcer.add_named_grouping_policy(ptype, *rule)
                else:
                    enforcer.add_named_policy(ptype, *rule)
            self._after_update()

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


def _matching(scope: RuleScope) -> ColumnElement[bool]:
    table = CasbinRule.__table__
    return and_(true(), *(table.c[f"v{i}"] == v for i, v in scope.by_index().items()))


_VALUES = tuple(f"v{i}" for i in range(6))


def _row(rule: CasbinRule) -> _Row:
    values = (rule.v0, rule.v1, rule.v2, rule.v3, rule.v4, rule.v5)
    return (rule.ptype, *(v for v in values if v is not None))
