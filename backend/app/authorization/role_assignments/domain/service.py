import copy
from typing import Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from psycopg.errors import UniqueViolation
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.authorization.role_assignments.decisions import lock_assignment
from app.authorization.role_assignments.domain.model import DomainRoleAssignment
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Prototype, Scope
from app.authorization.sync import AuthorizationSync
from app.configuration.domains.service import DomainService
from app.database.database import ensure_exists
from app.groups.model import Group
from app.identities.model import ensure_identity_exists
from app.identities.type import IdentityType
from app.machine_users.model import MachineUser
from app.users.model import User, ensure_user_active


class DomainRoleAssignmentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_assignments(
        self,
        *,
        domain_id: Optional[UUID] = None,
        identity_id: Optional[UUID] = None,
        role_id: Optional[UUID] = None,
    ) -> Sequence[DomainRoleAssignment]:
        query = select(DomainRoleAssignment).options(
            joinedload(DomainRoleAssignment.identity).selectin_polymorphic(
                [User, Group, MachineUser]
            )
        )
        if domain_id is not None:
            query = query.where(DomainRoleAssignment.domain_id == domain_id)
        if identity_id is not None:
            query = query.where(DomainRoleAssignment.identity_id == identity_id)
        if role_id is not None:
            query = query.where(DomainRoleAssignment.role_id == role_id)
        return self.db.scalars(query).all()

    def create_assignment(
        self, domain_id: UUID, identity_id: UUID, role_id: UUID
    ) -> DomainRoleAssignment:
        self._ensure_assignable(role_id, identity_id)
        DomainService(self.db).ensure_assignable(domain_id)
        assignment = DomainRoleAssignment(
            domain_id=domain_id, identity_id=identity_id, role_id=role_id
        )
        try:
            with self.db.begin_nested():
                self.db.add(assignment)
        except IntegrityError as error:
            if not isinstance(error.orig, UniqueViolation):
                raise
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role assignment already exists for this identity and domain.",
            ) from error
        AuthorizationSync(self.db).invalidate(assignment)
        return assignment

    def update_assignment(self, id_: UUID, role_id: UUID) -> DomainRoleAssignment:
        assignment = self._lock_with_domain(id_)
        role = self._ensure_assignable(role_id, assignment.identity_id)
        if role.prototype != Prototype.OWNER:
            self._ensure_not_last_owner(assignment)
        DomainService(self.db).ensure_assignable(assignment.domain_id)
        assignment.role_id = role_id
        AuthorizationSync(self.db).invalidate(assignment)
        self.db.refresh(assignment)
        return assignment

    def delete_assignment(self, id_: UUID) -> DomainRoleAssignment:
        assignment = self._lock_with_domain(id_)
        self._ensure_not_last_owner(assignment)
        result = copy.deepcopy(assignment)
        self.db.delete(assignment)
        AuthorizationSync(self.db).invalidate(assignment)
        return result

    def _lock_with_domain(self, id_: UUID) -> DomainRoleAssignment:
        # The Domain lock comes first so concurrent Owner removals queue instead of deadlocking on each other's rows
        domain_id = ensure_exists(id_, self.db, DomainRoleAssignment).domain_id
        DomainService(self.db).lock(domain_id)
        return lock_assignment(self.db, DomainRoleAssignment, id_)

    def _ensure_assignable(self, role_id: UUID, identity_id: UUID) -> Role:
        role = self.db.get(Role, role_id)
        if role is None or role.scope != Scope.DOMAIN:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Role not found for this scope",
            )
        identity = ensure_identity_exists(identity_id, self.db)
        if role.prototype == Prototype.OWNER and identity.type != IdentityType.USER:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only users can be Domain owners",
            )
        ensure_user_active(identity_id, self.db)
        return role

    def _ensure_not_last_owner(self, assignment: DomainRoleAssignment) -> None:
        if assignment.role.prototype != Prototype.OWNER:
            return
        owners = self.db.scalar(
            select(func.count())
            .select_from(DomainRoleAssignment)
            .join(Role)
            .where(
                DomainRoleAssignment.domain_id == assignment.domain_id,
                Role.prototype == Prototype.OWNER,
            )
        )
        if owners is None or owners <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A Domain must keep at least one Owner",
            )
