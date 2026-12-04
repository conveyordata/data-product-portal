from typing import Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.admin.eligibility import EligibilityCheck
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
from app.core.authz.on_commit import on_commit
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
        model = RoleModel(**role.parse_pydantic_schema())
        model.prototype = prototype
        granted = EligibilityCheck(self.db, actor.id).ensure_may_create_role(model)
        self._ensure_scope_allows(role.scope, role.permissions)
        on_commit(self.db, AuthRole(granted.add()).sync)
        return model

    def update_role(self, id: UUID, request: UpdateRole, *, actor: User) -> Role:
        update = request.model_dump(exclude_unset=True, exclude_none=True)
        permissions = request.permissions or []
        granted = EligibilityCheck(self.db, actor.id).ensure_may_change_role(id)
        self._ensure_scope_allows(Scope(granted.row.scope), permissions)
        for k, v in update.items():
            setattr(granted.row, k, v)
        role = granted.save()
        on_commit(self.db, AuthRole(role).sync)
        return role

    def delete_role(self, id_: UUID, *, actor: User) -> Role:
        granted = EligibilityCheck(self.db, actor.id).ensure_may_change_role(id_)
        if granted.row.prototype != Prototype.CUSTOM:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This role cannot be deleted",
            )

        on_commit(self.db, AuthRole(granted.delete()).remove)
        return granted.row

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
            and scope != Scope.GLOBAL
        ):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                detail="Only global roles can let users become admin",
            )
