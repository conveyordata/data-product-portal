from typing import Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.role_assignments.global_.admin import AdminElevationService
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

    def get_role(self, role_id: UUID) -> RoleModel:
        return ensure_exists(role_id, self.db, RoleModel)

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
        self._ensure_may_grant(role.scope, role.permissions)
        AdminElevationService(self.db).ensure_may_change_eligibility(
            actor.id, permissions=role.permissions
        )
        model = RoleModel(**role.parse_pydantic_schema())
        model.prototype = prototype
        self.db.add(model)
        self.db.flush()
        return model

    def update_role(self, id: UUID, request: UpdateRole, *, actor: User) -> Role:
        role = self.get_role(id)
        update = request.model_dump(exclude_unset=True)
        permissions = request.permissions or []
        self._ensure_may_grant(Scope(role.scope), permissions)
        AdminElevationService(self.db).ensure_may_change_eligibility(
            actor.id, role_ids=[id], permissions=permissions
        )
        for k, v in update.items():
            setattr(role, k, v)

        self.db.flush()
        return role

    def delete_role(self, id_: UUID, *, actor: User) -> Role:
        role = self.get_role(id_)
        AdminElevationService(self.db).ensure_may_change_eligibility(
            actor.id, role_ids=[id_]
        )
        if role.prototype != Prototype.CUSTOM:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This role cannot be deleted",
            )

        self.db.delete(role)
        self.db.flush()
        return role

    def find_prototype(self, scope: Scope, prototype: Prototype) -> Role:
        return self.db.scalars(
            select(RoleModel)
            .where(RoleModel.scope == scope)
            .where(RoleModel.prototype == prototype)
        ).one()

    def _ensure_may_grant(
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
