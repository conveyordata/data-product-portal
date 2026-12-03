from typing import Callable, Generic, Iterable, Sequence, TypeVar
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, exists, func, select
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


class AdminService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def ensure_may_create_role(self, actor_id: UUID, role: Role) -> GrantedRow[Role]:
        self._lock()
        self._ensure_may_change(actor_id, permissions=role.permissions)
        return self._granted_role(actor_id, role)

    def ensure_may_change_role(
        self,
        actor_id: UUID,
        role_id: UUID,
        *,
        permissions: Iterable[AuthorizationAction] = (),
    ) -> GrantedRow[Role]:
        self._lock()
        self._ensure_may_change(actor_id, role_ids=[role_id], permissions=permissions)
        return self._granted_role(
            actor_id, ensure_exists(role_id, self.db, Role, populate_existing=True)
        )

    def ensure_may_assign_role(
        self, actor_id: UUID, assignment: GlobalRoleAssignment
    ) -> GrantedRow[GlobalRoleAssignment]:
        self._lock()
        self._ensure_may_change(actor_id, role_ids=[assignment.role_id])
        return self._granted_assignment(actor_id, assignment)

    def ensure_may_change_assignment(
        self, actor_id: UUID, assignment_id: UUID, *, new_role_id: UUID | None = None
    ) -> GrantedRow[GlobalRoleAssignment]:
        self._lock()
        assignment = ensure_exists(
            assignment_id, self.db, GlobalRoleAssignment, populate_existing=True
        )
        role_ids = [assignment.role_id]
        if new_role_id is not None:
            role_ids.append(new_role_id)
        self._ensure_may_change(actor_id, role_ids=role_ids)
        return self._granted_assignment(actor_id, assignment)

    def ensure_may_change_groups(
        self, actor_id: UUID, group_ids: Iterable[UUID]
    ) -> GroupGrant:
        checked = frozenset(group_ids)
        self._lock()
        self._ensure_may_change(actor_id, group_ids=checked)
        return GroupGrant(self.db, checked)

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

    def _granted_role(self, actor_id: UUID, role: Role) -> GrantedRow[Role]:
        return GrantedRow(
            self.db,
            role,
            lambda row: self._ensure_may_change(actor_id, permissions=row.permissions),
        )

    def _granted_assignment(
        self, actor_id: UUID, assignment: GlobalRoleAssignment
    ) -> GrantedRow[GlobalRoleAssignment]:
        return GrantedRow(
            self.db,
            assignment,
            lambda row: self._ensure_may_change(actor_id, role_ids=[row.role_id]),
        )

    def _lock(self) -> None:
        self.db.execute(
            select(func.pg_advisory_xact_lock(func.hashtext(_ELIGIBILITY_LOCK)))
        )

    def _ensure_may_change(
        self,
        actor_id: UUID,
        *,
        role_ids: Iterable[UUID] = (),
        group_ids: Iterable[UUID] = (),
        permissions: Iterable[AuthorizationAction] = (),
    ) -> None:
        if self.db.scalar(select(user_is_admin_clause(actor_id))):
            return
        privileged = self._privileged_role_ids()
        if (
            AuthorizationAction.GLOBAL__BECOME_ADMIN in permissions
            or not privileged.isdisjoint(role_ids)
            or self._groups_hold_any_role(list(group_ids), privileged)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an admin can change who may become admin",
            )

    def _privileged_role_ids(self) -> set[UUID]:
        return set(
            self.db.scalars(
                select(Role.id).where(
                    Role.permissions.contains(
                        [AuthorizationAction.GLOBAL__BECOME_ADMIN]
                    )
                )
            )
        )

    def _groups_hold_any_role(self, group_ids: list[UUID], role_ids: set[UUID]) -> bool:
        return bool(group_ids and role_ids) and bool(
            self.db.scalar(
                select(
                    exists().where(
                        GlobalRoleAssignment.identity_id.in_(group_ids),
                        GlobalRoleAssignment.role_id.in_(role_ids),
                        GlobalRoleAssignment.decision.in_(
                            (DecisionStatus.APPROVED, DecisionStatus.PENDING)
                        ),
                    )
                )
            )
        )
