from typing import Any, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import asc, func, select
from sqlalchemy.orm import Session, selectinload

from app.authorization.admin.eligibility import EligibilityCheck
from app.authorization.sync import AuthorizationSync
from app.database.database import UNFILTERED, ensure_exists
from app.groups.model import Group, GroupMembership, ensure_group_exists
from app.groups.schema_request import GroupCreate, GroupUpdate
from app.groups.schema_response import (
    GroupCreateResponse,
    GroupGet,
    GroupUpdateResponse,
)
from app.identities.model import Identity
from app.identities.schema_response import (
    IdentityBatchCreateError,
    IdentityBatchCreateResponse,
)
from app.identities.service import validate_batch_create_items
from app.identities.type import IdentityType
from app.users.model import User as UserModel
from app.users.model import ensure_users_active


class GroupService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_memberships(self, group_id: UUID | None = None) -> list[GroupMembership]:
        query = select(GroupMembership).order_by(
            asc(GroupMembership.member_identity_id)
        )
        if group_id is not None:
            query = query.where(GroupMembership.group_id == group_id)

        return list(self.db.scalars(query).all())

    def get_members(self, group_id: UUID) -> Sequence[GroupMembership]:
        ensure_group_exists(group_id, self.db)
        return self.list_memberships(group_id)

    def add_members(
        self,
        group_id: UUID,
        member_identity_ids: list[UUID],
        *,
        actor: UserModel,
    ) -> None:
        """
        Adds members in batch to a group. Already existing members are ignored.
        """
        requested_ids = set(member_identity_ids)
        if not requested_ids:
            return
        grant = EligibilityCheck(self.db, actor.id).ensure_may_change_groups([group_id])

        self._lock_group(group_id)
        self._validate_member_identities(requested_ids)
        ensure_users_active(requested_ids - self._member_ids(group_id), self.db)

        grant.insert_members(group_id, requested_ids)

    def remove_members(
        self,
        group_id: UUID,
        member_identity_ids: list[UUID],
        *,
        actor: UserModel,
    ) -> None:
        """
        Removes members in batch to a group. Silently ignores missing members.
        """
        requested_ids = set(member_identity_ids)
        if not requested_ids:
            return
        grant = EligibilityCheck(self.db, actor.id).ensure_may_change_groups([group_id])

        self._lock_group(group_id)

        grant.remove_members(group_id, requested_ids)

    def replace_members(
        self,
        group_id: UUID,
        member_identity_ids: list[UUID],
        *,
        actor: UserModel,
    ) -> None:
        """
        Allows a full replacement of the members of a group.
        """
        requested_ids = set(member_identity_ids)
        if not requested_ids:
            return
        grant = EligibilityCheck(self.db, actor.id).ensure_may_change_groups([group_id])

        self._lock_group(group_id)
        self._validate_member_identities(requested_ids)

        current_ids = self._member_ids(group_id)

        ids_to_add = requested_ids - current_ids
        ids_to_remove = current_ids - requested_ids
        ensure_users_active(ids_to_add, self.db)

        if ids_to_add:
            grant.insert_members(group_id, ids_to_add)
        if ids_to_remove:
            grant.remove_members(group_id, ids_to_remove)

    def delete_group(self, group_id: UUID, *, actor: UserModel) -> None:
        grant = EligibilityCheck(self.db, actor.id).ensure_may_change_groups([group_id])
        group = ensure_exists(
            group_id,
            self.db,
            Group,
            options=[selectinload(Group.input_ports)],
            execution_options=UNFILTERED,
            populate_existing=True,
        )
        grant.delete(group)
        AuthorizationSync(self.db).invalidate(group)

    def delete_groups_batch(self, ids: list[UUID], *, actor: UserModel) -> None:
        grant = EligibilityCheck(self.db, actor.id).ensure_may_change_groups(ids)
        groups = self.db.scalars(
            select(Group)
            .where(Group.id.in_(ids))
            .options(selectinload(Group.memberships), selectinload(Group.input_ports))
            .execution_options(populate_existing=True),
            execution_options=UNFILTERED,
        ).all()
        grant.delete(*groups)
        AuthorizationSync(self.db).invalidate(*groups)

    def get_groups_ids_identity_is_member_of(self, identity_id: UUID) -> list[UUID]:
        return list(
            self.db.scalars(
                select(GroupMembership.group_id).where(
                    GroupMembership.member_identity_id == identity_id
                )
            ).all()
        )

    def get_groups(self) -> Sequence[GroupGet]:
        return self.db.scalars(
            select(Group).order_by(asc(Group.display_name), asc(Group.external_id))
        ).all()

    def get_group(self, group_id: UUID) -> GroupGet:
        return ensure_group_exists(group_id, self.db)

    def create_group(self, group: GroupCreate) -> GroupCreateResponse:
        self._ensure_external_id_available(group.external_id)
        group_model = Group(**group.parse_pydantic_schema())
        self.db.add(group_model)
        self.db.flush()

        return GroupCreateResponse(id=group_model.id)

    def create_groups_batch(
        self,
        items: list[Any],
    ) -> IdentityBatchCreateResponse:
        validated_groups, errors = validate_batch_create_items(
            items,
            GroupCreate,
        )

        external_ids = {group.external_id for group in validated_groups}

        unavailable_external_ids: set[str] = (
            set(
                self.db.scalars(
                    select(Group.external_id).where(Group.external_id.in_(external_ids))
                ).all()
            )
            if external_ids
            else set()
        )

        groups: list[Group] = []
        for group in validated_groups:
            if group.external_id in unavailable_external_ids:
                errors.append(
                    IdentityBatchCreateError(
                        item=group,
                        errors=["A group with this external ID already exists."],
                    )
                )
                continue

            # Reserve the ID so later duplicates in this request are rejected.
            unavailable_external_ids.add(group.external_id)
            groups.append(Group(**group.parse_pydantic_schema()))

        self.db.add_all(groups)
        self.db.flush()

        return IdentityBatchCreateResponse(
            ids=[group.id for group in groups],
            errors=errors,
        )

    def update_group(self, group_id: UUID, group: GroupUpdate) -> GroupUpdateResponse:
        current_group = ensure_group_exists(group_id, self.db)
        current_group.display_name = group.display_name
        self.db.flush()
        return GroupUpdateResponse(id=current_group.id)

    def _ensure_external_id_available(self, external_id: str) -> None:
        query = select(Group.id).where(Group.external_id == external_id)
        if self.db.scalar(query) is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A group with this external ID already exists.",
            )

    def _member_ids(self, group_id: UUID) -> set[UUID]:
        return set(
            self.db.scalars(
                select(GroupMembership.member_identity_id).where(
                    GroupMembership.group_id == group_id,
                )
            ).all()
        )

    def _validate_member_identities(
        self,
        member_identity_ids: set[UUID],
    ) -> None:
        """
        Validates a list of member identity IDs to ensure they exist and correspond to
        users or machine users.

        For performance reasons, only one query is performed to check the validity
        of both conditions.
        """
        valid_count = self.db.scalar(
            select(func.count(Identity.id)).where(
                Identity.id.in_(member_identity_ids),
                Identity.type.in_(
                    (
                        IdentityType.USER.value,
                        IdentityType.MACHINE_USER.value,
                    )
                ),
            )
        )
        if valid_count != len(member_identity_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "All member identities must exist and be users or machine users."
                ),
            )

    def _lock_group(self, group_id: UUID) -> None:
        locked_group_id = self.db.scalar(
            select(Group.id).where(Group.id == group_id).with_for_update(of=Group)
        )
        if locked_group_id is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Group {group_id} does not exist",
            )
