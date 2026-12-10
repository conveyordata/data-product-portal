from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.authorization.admin.elevations import AdminElevations
from app.authorization.casbin.enforcer import CasbinEnforcer  # noqa: TID251
from app.core.auth.auth import AuthenticatedUser
from app.database.deps import DbSession
from app.database.visibility import is_member_of_consuming_data_product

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
        if CasbinEnforcer().allows(sub=sub, dom=dom, obj=obj, act=act, parent=parent):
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
