from typing import Callable, Sequence, Union
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.authorization.admin.elevations import AdminElevations
from app.authorization.casbin_sync import CasbinSync
from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.role_assignments.output_port.model import (
    DatasetRoleAssignment,
)
from app.database.database import OM, ensure_exists
from app.users.model import User

RoleAssignment = Union[
    DataProductRoleAssignment, DatasetRoleAssignment, GlobalRoleAssignment
]


def lock_assignment(db: Session, model: type[OM], id_: UUID) -> OM:
    return ensure_exists(
        id_, db, model, with_for_update={"of": model}, populate_existing=True
    )


def ensure_can_decide(assignment: RoleAssignment, decision: DecisionStatus) -> None:
    if assignment.decision not in (DecisionStatus.PENDING, decision):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This assignment was already decided",
        )
    if decision == DecisionStatus.APPROVED and assignment.role_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot approve a request that does not have a role assignment",
        )


def resync_approved_role(db: Session, assignment: RoleAssignment) -> None:
    if assignment.decision == DecisionStatus.APPROVED:
        CasbinSync.after_commit(db).assignment(assignment)


def submit_for_approval(
    db: Session,
    actor: User,
    approvers: Callable[[], Sequence[User]],
    approve: Callable[[], object],
) -> Sequence[User]:
    if not AdminElevations(db).is_admin(actor.id):
        found = approvers()
        if actor.id not in {approver.id for approver in found}:
            return found
    approve()
    return ()
