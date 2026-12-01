from typing import Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.admin.service import AdminService
from app.authorization.roles.auth import AuthRole
from app.authorization.roles.model import Role as RoleModel
from app.authorization.roles.schema import (
    CreateRole,
    Prototype,
    Role,
    Scope,
    UpdateRole,
)
from app.core.authz.actions import AuthorizationAction
from app.database.database import ensure_exists
from app.users.schema import User


class RoleService:
    def __init__(self, db: Session):
        self.db = db

    def get_roles(self, scope: Optional[Scope] = None) -> Sequence[Role]:
        query = select(RoleModel)
        if scope:
            query = query.where(RoleModel.scope == scope)
        return self.db.scalars(query.order_by(RoleModel.created_on)).all()

    def create_role(
        self,
        role: CreateRole,
        *,
        actor: User,
        prototype: Prototype = Prototype.CUSTOM,
    ) -> Role:
        self._ensure_scope_allows(role.scope, role.permissions)
        AdminService(self.db).ensure_may_grant_role(
            actor.id, permissions=role.permissions
        )
        model = RoleModel(**role.parse_pydantic_schema())
        model.prototype = prototype
        self.db.add(model)
        self.db.flush()
        AuthRole(model).sync()
        return model

    def update_role(self, id: UUID, request: UpdateRole, *, actor: User) -> Role:
        update = request.model_dump(exclude_unset=True)
        permissions = request.permissions or []
        AdminService(self.db).ensure_may_grant_role(
            actor.id, role_id=id, permissions=permissions
        )
        role = ensure_exists(id, self.db, RoleModel, populate_existing=True)
        self._ensure_scope_allows(Scope(role.scope), permissions)
        for k, v in update.items():
            setattr(role, k, v)

        self.db.flush()
        AuthRole(role).sync()
        return role

    def delete_role(self, id_: UUID, *, actor: User) -> Role:
        AdminService(self.db).ensure_may_grant_role(actor.id, role_id=id_)
        role = ensure_exists(id_, self.db, RoleModel, populate_existing=True)
        if role.prototype != Prototype.CUSTOM:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This role cannot be deleted",
            )

        auth_role = AuthRole(role)
        self.db.delete(role)
        self.db.flush()
        auth_role.remove()
        return role

    def find_prototype(self, scope: Scope, prototype: Prototype) -> Role:
        return self.db.scalars(
            select(RoleModel)
            .where(RoleModel.scope == scope)
            .where(RoleModel.prototype == prototype)
        ).one()

    def _ensure_scope_allows(
        self, scope: Scope, permissions: list[AuthorizationAction]
    ) -> None:
        if (
            AuthorizationAction.GLOBAL__BECOME_ADMIN in permissions
            and scope is not Scope.GLOBAL
        ):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                detail="Only global roles can let users become admin",
            )
