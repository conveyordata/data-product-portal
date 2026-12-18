from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.authorization.admin.elevations import AdminElevations
from app.authorization.casbin.enforcer import CasbinEnforcer  # noqa: TID251
from app.core.auth.auth import AuthenticatedIdentity
from app.database.deps import DbSession
from app.database.visibility import is_member_of_consuming_data_product
from app.machine_users.model import machine_user_scope

from .actions import AuthorizationAction
from .resolvers import SubjectResolver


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
    ) -> "Check":
        return Check(action, resolver, object_id)

    @classmethod
    def all_of(cls, *rules: "Enforcement") -> "Enforcement":
        return _AllOf(rules)

    @classmethod
    def any_of(cls, *rules: "Enforcement") -> "Enforcement":
        return _AnyOf(rules)

    def has_access(
        self,
        *,
        sub: str,
        dom: str,
        obj: str,
        act: AuthorizationAction,
        parent: str = "*",
    ) -> bool:
        try:
            user_id = UUID(sub)
        except ValueError:
            return CasbinEnforcer().allows(
                sub=sub, dom=dom, obj=obj, act=act, parent=parent
            )
        if not self._within_scope(user_id, obj, parent):
            return False
        if CasbinEnforcer().allows(sub=sub, dom=dom, obj=obj, act=act, parent=parent):
            return True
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

    def _within_scope(self, identity_id: UUID, obj: str, parent: str) -> bool:
        scope = machine_user_scope(self.db, identity_id)
        return scope is None or str(scope) in (obj, parent)


class Enforcement(ABC):
    async def __call__(
        self,
        request: Request,
        identity: AuthenticatedIdentity,
        db: DbSession,
    ) -> None:
        if not await self.allows(request, str(identity.id), db):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to perform this action",
            )

    @abstractmethod
    async def allows(self, request: Request, sub: str, db: Session) -> bool: ...

    @abstractmethod
    def checks(self) -> tuple["Check", ...]: ...


@dataclass(frozen=True)
class Check(Enforcement):
    action: AuthorizationAction
    resolver: type[SubjectResolver]
    object_id: str

    async def allows(self, request: Request, sub: str, db: Session) -> bool:
        context = self.resolver.context(
            db, await self.resolver.resolve_id(request, self.object_id, db)
        )
        return Authorization(db).has_access(
            sub=sub,
            dom=context.domain_id,
            obj=context.object_id,
            parent=context.parent_id,
            act=self.action,
        )

    def checks(self) -> tuple["Check", ...]:
        return (self,)


@dataclass(frozen=True)
class _Combination(Enforcement, ABC):
    rules: tuple[Enforcement, ...]

    def __post_init__(self) -> None:
        if len(self.rules) < 2:
            raise ValueError(f"{type(self).__name__} needs at least two rules")

    def checks(self) -> tuple[Check, ...]:
        return tuple(check for rule in self.rules for check in rule.checks())


@dataclass(frozen=True)
class _AllOf(_Combination):
    async def allows(self, request: Request, sub: str, db: Session) -> bool:
        for rule in self.rules:
            if not await rule.allows(request, sub, db):
                return False
        return True


@dataclass(frozen=True)
class _AnyOf(_Combination):
    async def allows(self, request: Request, sub: str, db: Session) -> bool:
        for rule in self.rules:
            if await rule.allows(request, sub, db):
                return True
        return False
