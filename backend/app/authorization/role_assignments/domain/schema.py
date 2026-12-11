from typing import Sequence
from uuid import UUID

from pydantic import BaseModel

from app.authorization.role_assignments.domain.model import (
    DomainRoleAssignment as DomainRoleAssignmentModel,
)
from app.authorization.roles.schema import Role
from app.configuration.domains.schema import Domain
from app.identities.schema import IdentityGet
from app.shared.schema import ORMModel


class CreateDomainRoleAssignment(BaseModel):
    domain_id: UUID
    identity_id: UUID
    role_id: UUID


class ModifyDomainRoleAssignment(BaseModel):
    role_id: UUID


class DomainRoleAssignmentResponse(ORMModel):
    id: UUID
    domain: Domain
    identity: IdentityGet
    role: Role

    class Meta:
        orm_model = DomainRoleAssignmentModel


class ListDomainRoleAssignmentsResponse(ORMModel):
    role_assignments: Sequence[DomainRoleAssignmentResponse]


class DeleteDomainRoleAssignmentResponse(ORMModel):
    id: UUID
    domain_id: UUID
