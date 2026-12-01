from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic.json_schema import SkipJsonSchema

from app.authorization.role_assignments.global_.schema import (
    CreateGlobalRoleAssignment,
    DecideGlobalRoleAssignment,
    DeleteGlobalRoleAssignmentResponse,
    GlobalRoleAssignmentResponse,
    ListGlobalRoleAssignmentsResponse,
    ModifyGlobalRoleAssignment,
    RoleAssignmentRequest,
    UpdateGlobalRoleAssignment,
)
from app.authorization.role_assignments.global_.service import RoleAssignmentService
from app.core.auth.auth import AuthenticatedUser
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import EmptyResolver
from app.database.deps import DbSession

router = APIRouter(prefix="/v2/authz/role_assignments/global")


@router.post(
    "",
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__CREATE_USER, resolver=EmptyResolver)
        )
    ],
)
def create_global_role_assignment(
    request: CreateGlobalRoleAssignment,
    db: DbSession,
    user: AuthenticatedUser,
) -> GlobalRoleAssignmentResponse:
    return RoleAssignmentService(db).create_assignment(
        RoleAssignmentRequest(identity_id=request.identity_id, role_id=request.role_id),
        actor=user,
    )


@router.delete(
    "/{id}",
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__DELETE_USER, resolver=EmptyResolver)
        )
    ],
)
def delete_global_role_assignment(
    id: UUID,
    db: DbSession,
    user: AuthenticatedUser,
) -> DeleteGlobalRoleAssignmentResponse:
    assignment = RoleAssignmentService(db).delete_assignment(id, actor=user)
    return DeleteGlobalRoleAssignmentResponse(id=assignment.id)


@router.get("")
def list_global_role_assignments(
    db: DbSession,
    identity_id: Annotated[UUID | SkipJsonSchema[None], Query()] = None,
    role_id: Annotated[UUID | SkipJsonSchema[None], Query()] = None,
) -> ListGlobalRoleAssignmentsResponse:
    return ListGlobalRoleAssignmentsResponse(
        role_assignments=RoleAssignmentService(db).list_assignments(
            identity_id=identity_id,
            role_id=role_id,
        )
    )


@router.post(
    "/{id}/decide",
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__CREATE_USER, resolver=EmptyResolver)
        )
    ],
)
def decide_global_role_assignment(
    id: UUID,
    request: DecideGlobalRoleAssignment,
    db: DbSession,
    user: AuthenticatedUser,
) -> GlobalRoleAssignmentResponse:
    service = RoleAssignmentService(db)
    service.ensure_can_decide(id, request.decision)

    return service.update_assignment(
        UpdateGlobalRoleAssignment(id=id, decision=request.decision), actor=user
    )


@router.put(
    "/{id}/role",
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__CREATE_USER, resolver=EmptyResolver)
        )
    ],
)
def modify_global_role_assignment(
    id: UUID,
    request: ModifyGlobalRoleAssignment,
    db: DbSession,
    user: AuthenticatedUser,
) -> GlobalRoleAssignmentResponse:
    return RoleAssignmentService(db).update_assignment(
        UpdateGlobalRoleAssignment(id=id, role_id=request.role_id), actor=user
    )
