from typing import Callable, Iterable, Optional, TypeVar, Union
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.authorization.admin.elevations import AdminElevations
from app.authorization.role_assignments.auth import AuthAssignment
from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.role_assignments.output_port.model import (
    DatasetRoleAssignment,
)
from app.database.database import ensure_exists
from app.users.schema import User

RoleAssignment = Union[
    DataProductRoleAssignment, DatasetRoleAssignment, GlobalRoleAssignment
]
LockedAssignment = TypeVar(
    "LockedAssignment", DataProductRoleAssignment, DatasetRoleAssignment
)


def lock_assignment(
    db: Session, model: type[LockedAssignment], id_: UUID
) -> LockedAssignment:
    return ensure_exists(
        id_, db, model, with_for_update={"of": model}, populate_existing=True
    )


def may_approve(
    db: Session, actor: User, approvers: Callable[[], Iterable[User]]
) -> bool:
    return AdminElevations(db).is_admin(actor.id) or actor.id in {
        approver.id for approver in approvers()
    }


def ensure_can_decide(assignment: RoleAssignment, decision: DecisionStatus) -> None:
    if assignment.decision not in (DecisionStatus.PENDING, decision):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="This assignment was already decided",
        )
    if decision == DecisionStatus.APPROVED and assignment.role_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot approve a request that does not have a role assignment",
        )


def sync_approved_role(
    auth: Callable[..., AuthAssignment],
    assignment: RoleAssignment,
    previous_role_id: Optional[UUID],
) -> None:
    if assignment.decision != DecisionStatus.APPROVED:
        return
    if assignment.role_id == previous_role_id:
        auth(assignment).add()
    else:
        auth(assignment, previous_role_id=previous_role_id).swap()


def remove_approved_role(
    auth: Callable[..., AuthAssignment], assignment: RoleAssignment
) -> None:
    if assignment.decision == DecisionStatus.APPROVED:
        auth(assignment).remove()
