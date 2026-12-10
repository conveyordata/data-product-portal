from uuid import UUID

from fastapi import APIRouter, Depends

from app.authorization.roles.schema import (
    CreateRole,
    GetRolesResponse,
    Role,
    Scope,
    UpdateRole,
)
from app.authorization.roles.service import RoleService
from app.core.auth.auth import AuthenticatedUser
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import EmptyResolver
from app.database.deps import DbSession

router = APIRouter(tags=["Authorization - Roles"], prefix="/v2/authz/roles")


@router.post(
    "",
    responses={
        200: {
            "description": "Role successfully created",
            "content": {
                "application/json": {"example": {"id": "random id of the new role"}}
            },
        },
    },
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__UPDATE_CONFIGURATION, EmptyResolver)
        ),
    ],
)
def create_role(
    request: CreateRole,
    db: DbSession,
    user: AuthenticatedUser,
) -> Role:
    return RoleService(db).create_role(request, actor=user)


@router.delete(
    "/{id}",
    responses={
        404: {
            "description": "Role not found",
            "content": {"application/json": {"example": {"detail": "Role not found"}}},
        },
        409: {
            "description": "Role still has assignments or requests",
            "content": {
                "application/json": {
                    "example": {"detail": "This role still has assignments or requests"}
                }
            },
        },
    },
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__UPDATE_CONFIGURATION, EmptyResolver)
        ),
    ],
)
def remove_role(id: UUID, db: DbSession, user: AuthenticatedUser) -> None:
    RoleService(db).delete_role(id, actor=user)


@router.put(
    "/{id}",
    responses={
        200: {
            "description": "Role successfully updated",
            "content": {
                "application/json": {"example": {"id": "id of the updated role"}}
            },
        },
    },
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__UPDATE_CONFIGURATION, EmptyResolver)
        ),
    ],
)
def update_role(
    id: UUID,
    request: UpdateRole,
    db: DbSession,
    user: AuthenticatedUser,
) -> Role:
    return RoleService(db).update_role(id, request, actor=user)


@router.get("/{scope}")
def get_roles(scope: Scope, db: DbSession) -> GetRolesResponse:
    return GetRolesResponse(roles=RoleService(db).get_roles(scope))
