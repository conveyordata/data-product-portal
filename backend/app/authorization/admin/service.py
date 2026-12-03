from typing import Callable, Generic, Iterable, Sequence, TypeVar
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, delete, exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.authorization.admin.elevations import (
    ADMIN_MAX_ELEVATION,
    AdminElevations,
    user_is_admin_clause,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.roles.model import Role
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.core.authz.actions import AuthorizationAction
from app.core.logging import logger
from app.database.database import ensure_exists
from app.events.enums import EventEntityType, EventType
from app.events.schema import CreateEvent
from app.events.service import EventService
from app.groups.model import Group, GroupMembership
from app.shared.model import naive_utc_now
from app.users.model import User

_ELIGIBILITY_LOCK = "admin_eligibility"
_PRIVILEGED: ColumnElement[bool] = Role.permissions.contains(
    [AuthorizationAction.GLOBAL__BECOME_ADMIN]
)
Row = TypeVar("Row", Role, GlobalRoleAssignment)


class GrantedRow(Generic[Row]):
    def __init__(
        self, db: Session, row: Row, ensure_may_write: Callable[[Row], None]
    ) -> None:
        self._db = db
        self._ensure_may_write: Callable[[Row], None] = ensure_may_write
        self.row: Row = row

    def add(self) -> Row:
        self._db.add(self.row)
        return self.save()

    def save(self) -> Row:
        with self._db.no_autoflush:
            self._ensure_may_write(self.row)
        self._db.flush()
        return self.row

    def delete(self) -> Row:
        self._db.delete(self.row)
        self._db.flush()
        return self.row


class GroupGrant:
    def __init__(self, db: Session, group_ids: frozenset[UUID]) -> None:
        self._db = db
        self._group_ids = group_ids

    def insert_members(self, group_id: UUID, member_ids: set[UUID]) -> Sequence[UUID]:
        self._ensure_checked(group_id)
        return self._db.scalars(
            insert(GroupMembership)
            .values(
                [
                    {"group_id": group_id, "member_identity_id": member_id}
                    for member_id in member_ids
                ]
            )
            .on_conflict_do_nothing(
                index_elements=[
                    GroupMembership.group_id,
                    GroupMembership.member_identity_id,
                ]
            )
            .returning(GroupMembership.member_identity_id)
        ).all()

    def remove_members(self, group_id: UUID, member_ids: set[UUID]) -> Sequence[UUID]:
        self._ensure_checked(group_id)
        return self._db.scalars(
            delete(GroupMembership)
            .where(
                GroupMembership.group_id == group_id,
                GroupMembership.member_identity_id.in_(member_ids),
            )
            .returning(GroupMembership.member_identity_id)
        ).all()

    def delete(self, *groups: Group) -> None:
        for group in groups:
            self._ensure_checked(group.id)
            self._db.delete(group)
        self._db.flush()

    def _ensure_checked(self, group_id: UUID) -> None:
        if group_id not in self._group_ids:
            raise ValueError(f"Group {group_id} was not checked for this change")


class EligibilityCheck:
    def __init__(self, db: Session, actor_id: UUID) -> None:
        self.db = db
        self.actor_id = actor_id

    def ensure_may_create_role(self, role: Role) -> GrantedRow[Role]:
        self._lock()
        return self._granted_role(role)

    def ensure_may_change_role(self, role_id: UUID) -> GrantedRow[Role]:
        self._lock()
        self._ensure_admin_if(self._is_privileged(role_id))
        return self._granted_role(
            ensure_exists(role_id, self.db, Role, populate_existing=True)
        )

    def ensure_may_assign_role(
        self, assignment: GlobalRoleAssignment
    ) -> GrantedRow[GlobalRoleAssignment]:
        self._lock()
        return self._granted_assignment(assignment)

    def ensure_may_change_assignment(
        self, assignment_id: UUID
    ) -> GrantedRow[GlobalRoleAssignment]:
        self._lock()
        assignment = ensure_exists(
            assignment_id, self.db, GlobalRoleAssignment, populate_existing=True
        )
        self._ensure_admin_if(self._is_privileged(assignment.role_id))
        return self._granted_assignment(assignment)

    def ensure_may_change_groups(self, group_ids: Iterable[UUID]) -> GroupGrant:
        checked = frozenset(group_ids)
        self._lock()
        self._ensure_admin_if(self._groups_hold_privileged_role(checked))
        return GroupGrant(self.db, checked)

    def _granted_role(self, role: Role) -> GrantedRow[Role]:
        return GrantedRow(
            self.db,
            role,
            lambda row: self._ensure_admin_if(
                AuthorizationAction.GLOBAL__BECOME_ADMIN in row.permissions
            ),
        )

    def _granted_assignment(
        self, assignment: GlobalRoleAssignment
    ) -> GrantedRow[GlobalRoleAssignment]:
        return GrantedRow(
            self.db,
            assignment,
            lambda row: self._ensure_admin_if(self._is_privileged(row.role_id)),
        )

    def _lock(self) -> None:
        self.db.execute(
            select(func.pg_advisory_xact_lock(func.hashtext(_ELIGIBILITY_LOCK)))
        )

    def _ensure_admin_if(self, touches_privilege: bool) -> None:
        if touches_privilege and not self.db.scalar(
            select(user_is_admin_clause(self.actor_id))
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an admin can change who may become admin",
            )

    def _is_privileged(self, role_id: UUID) -> bool:
        return bool(
            self.db.scalar(select(exists().where(Role.id == role_id, _PRIVILEGED)))
        )

    def _groups_hold_privileged_role(self, group_ids: frozenset[UUID]) -> bool:
        return bool(group_ids) and bool(
            self.db.scalar(
                select(
                    exists()
                    .where(
                        GlobalRoleAssignment.identity_id.in_(group_ids),
                        GlobalRoleAssignment.decision.in_(
                            (DecisionStatus.APPROVED, DecisionStatus.PENDING)
                        ),
                        _PRIVILEGED,
                    )
                    .where(GlobalRoleAssignment.role_id == Role.id)
                )
            )
        )


class AdminService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def recover_admin(self, email: str) -> None:
        matches = self.db.scalars(
            select(User).where(func.lower(User.email) == func.lower(email))
        ).all()
        exact = [match for match in matches if match.email == email]
        if not matches:
            raise LookupError(f"No user with email {email}")
        if len(exact) != 1 and len(matches) > 1:
            raise LookupError(
                f"Several users have email {email} in different capitals; "
                "type it exactly as stored"
            )
        user = exact[0] if exact else matches[0]
        system_account = self.db.scalar(
            select(User).where(User.external_id == SYSTEM_ACCOUNT_BOT_EXTERNAL_ID)
        )
        if system_account is None:
            raise LookupError("The system account is missing")
        AdminElevations(self.db).start(user.id, naive_utc_now() + ADMIN_MAX_ELEVATION)
        EventService(self.db).create_event(
            CreateEvent(
                name=EventType.ADMIN_ACCESS_RECOVERED,
                actor_id=system_account.id,
                subject_id=user.id,
                subject_type=EventEntityType.USER,
            )
        )
        logger.warning(
            f"{email} is admin for one hour, recovered from the command line"
        )
