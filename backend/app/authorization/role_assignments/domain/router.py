from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic.json_schema import SkipJsonSchema

from app.authorization.role_assignments.domain.schema import (
    CreateDomainRoleAssignment,
    DeleteDomainRoleAssignmentResponse,
    DomainRoleAssignmentResponse,
    ListDomainRoleAssignmentsResponse,
    ModifyDomainRoleAssignment,
)
from app.authorization.role_assignments.domain.service import (
    DomainRoleAssignmentService,
)
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import DomainResolver, DomainRoleAssignmentResolver
from app.database.deps import DbSession

router = APIRouter(prefix="/v2/authz/role_assignments/domain")


@router.get("")
def list_domain_role_assignments(
    db: DbSession,
    domain_id: Annotated[UUID | SkipJsonSchema[None], Query()] = None,
    identity_id: Annotated[UUID | SkipJsonSchema[None], Query()] = None,
    role_id: Annotated[UUID | SkipJsonSchema[None], Query()] = None,
) -> ListDomainRoleAssignmentsResponse:
    return ListDomainRoleAssignmentsResponse(
        role_assignments=DomainRoleAssignmentService(db).list_assignments(
            domain_id=domain_id, identity_id=identity_id, role_id=role_id
        )
    )


@router.post(
    "",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DOMAIN__CREATE_USER,
                resolver=DomainResolver,
                object_id="domain_id",
            )
        )
    ],
)
def create_domain_role_assignment(
    body: CreateDomainRoleAssignment, db: DbSession
) -> DomainRoleAssignmentResponse:
    return DomainRoleAssignmentService(db).create_assignment(
        domain_id=body.domain_id, identity_id=body.identity_id, role_id=body.role_id
    )


@router.put(
    "/{id}",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DOMAIN__UPDATE_USER, resolver=DomainRoleAssignmentResolver
            )
        )
    ],
)
def modify_domain_role_assignment(
    id: UUID, body: ModifyDomainRoleAssignment, db: DbSession
) -> DomainRoleAssignmentResponse:
    return DomainRoleAssignmentService(db).update_assignment(id, body.role_id)


@router.delete(
    "/{id}",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DOMAIN__DELETE_USER, resolver=DomainRoleAssignmentResolver
            )
        )
    ],
)
def delete_domain_role_assignment(
    id: UUID, db: DbSession
) -> DeleteDomainRoleAssignmentResponse:
    assignment = DomainRoleAssignmentService(db).delete_assignment(id)
    return DeleteDomainRoleAssignmentResponse(
        id=assignment.id, domain_id=assignment.domain_id
    )
