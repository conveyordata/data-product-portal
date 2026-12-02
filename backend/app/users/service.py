from datetime import datetime, timezone
from itertools import chain
from typing import Any, Final, Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import asc, or_, select
from sqlalchemy.orm import Session

from app.authorization.role_assignments.data_product.service import (
    RoleAssignmentService,
)
from app.data_products.output_port_technical_assets_link.service import (
    TechnicalAssetOutputPortService,
)
from app.data_products.output_ports.input_ports.service import InputPortService
from app.groups.model import Group, GroupMembership
from app.groups.schema_response import GroupGet
from app.identities.schema_response import (
    IdentityBatchCreateError,
    IdentityBatchCreateResponse,
)
from app.identities.service import validate_batch_create_items
from app.users.model import User, ensure_user_active, ensure_user_exists
from app.users.model import User as UserModel
from app.users.schema_request import CanBecomeAdminUpdate, UserCreate
from app.users.schema_response import (
    MyRequestsResponse,
    PendingActionResponse,
    Request,
    UserCreateResponse,
    UsersGet,
)

SYSTEM_ACCOUNT: Final[str] = "systemaccount@noreply.com"


class UserService:
    def __init__(self, db: Session):
        self.db = db

    def get_users(self, active: Optional[bool] = None) -> Sequence[UsersGet]:
        query = (
            select(UserModel)
            .outerjoin(UserModel.global_role)
            .where(UserModel.email != SYSTEM_ACCOUNT)
            .order_by(asc(UserModel.last_name), asc(UserModel.first_name))
        )
        if active is not None:
            query = query.where(
                UserModel.deactivated_at.is_(None)
                if active
                else UserModel.deactivated_at.is_not(None)
            )
        return self.db.scalars(query).all()

    def remove_user(self, id: UUID, actor: User) -> None:
        ensure_user_exists(id, self.db)
        self.remove_users_batch([id], actor)

    def remove_users_batch(self, ids: list[UUID], actor: User) -> None:
        self._lock_users_who_can_become_admin()
        users = self.db.scalars(
            select(UserModel)
            .where(UserModel.id.in_(ids))
            .order_by(UserModel.id)
            .with_for_update(of=UserModel.__table__)
            .execution_options(populate_existing=True)
        ).all()
        self._deactivate(users, actor)

    def reactivate_user(self, id: UUID) -> None:
        ensure_user_exists(id, self.db).deactivated_at = None
        self.db.flush()

    def create_user(self, user: UserCreate) -> UserCreateResponse:
        user = UserModel(**user.parse_pydantic_schema())
        self.db.add(user)
        self.db.flush()
        return UserCreateResponse(id=user.id)

    def create_users_batch(
        self,
        items: list[Any],
    ) -> IdentityBatchCreateResponse:
        validated_users, errors = validate_batch_create_items(
            items,
            UserCreate,
        )

        emails: set[str] = set()
        external_ids: set[str] = set()
        for user in validated_users:
            emails.add(user.email)
            external_ids.add(user.external_id)

        existing_users = (
            self.db.execute(
                select(UserModel.email, UserModel.external_id).where(
                    or_(
                        UserModel.email.in_(emails),
                        UserModel.external_id.in_(external_ids),
                    )
                )
            ).all()
            if validated_users
            else []
        )

        unavailable_emails: set[str] = set()
        unavailable_external_ids: set[str] = set()
        for email, external_id in existing_users:
            unavailable_emails.add(email)
            unavailable_external_ids.add(external_id)

        users: list[UserModel] = []
        for user in validated_users:
            item_errors: list[str] = []

            if user.email in unavailable_emails:
                item_errors.append("A user with this email already exists.")

            if user.external_id in unavailable_external_ids:
                item_errors.append("A user with this external ID already exists.")

            if item_errors:
                errors.append(
                    IdentityBatchCreateError(
                        item=user,
                        errors=item_errors,
                    )
                )
                continue

            # Reserve the ID's so later duplicates in this request are rejected.
            unavailable_emails.add(user.email)
            unavailable_external_ids.add(user.external_id)
            users.append(UserModel(**user.parse_pydantic_schema()))

        self.db.add_all(users)
        self.db.flush()

        return IdentityBatchCreateResponse(
            ids=[user.id for user in users],
            errors=errors,
        )

    def mark_tour_as_seen(self, user_id: UUID) -> None:
        user = ensure_user_exists(user_id, self.db)
        user.has_seen_tour = True
        self.db.flush()

    def set_can_become_admin(self, request: CanBecomeAdminUpdate) -> None:
        user = ensure_user_exists(request.user_id, self.db)
        if not request.can_become_admin:
            self._ensure_another_user_can_become_admin({user.id})
        if request.can_become_admin and not user.can_become_admin:
            ensure_user_active(user.id, self.db)
        user.can_become_admin = request.can_become_admin
        self.db.flush()

    def get_user_pending_actions(self, user: User) -> PendingActionResponse:
        input_port_actions = InputPortService(self.db).get_user_pending_actions(user)

        technical_asset_output_port_actions = TechnicalAssetOutputPortService(
            self.db
        ).get_user_pending_actions(user)
        data_product_role_assignment_actions = RoleAssignmentService(
            self.db
        ).get_pending_data_product_role_assignments(user)
        return PendingActionResponse(
            pending_actions=sorted(
                chain[Request](
                    input_port_actions,
                    technical_asset_output_port_actions,
                    data_product_role_assignment_actions,
                ),
                key=lambda action: (action.requested_on is None, action.requested_on),
            )
        )

    def get_user_requests(
        self, user: User, hide_old_inactive: bool
    ) -> MyRequestsResponse:
        input_port_requests = InputPortService(self.db).get_user_requests(
            user, hide_old_inactive
        )
        technical_asset_output_port_requests = TechnicalAssetOutputPortService(
            self.db
        ).get_user_requests(user, hide_old_inactive)
        data_product_role_requests = RoleAssignmentService(self.db).get_user_requests(
            user, hide_old_inactive
        )
        return MyRequestsResponse(
            my_requests=sorted(
                chain[Request](
                    input_port_requests,
                    technical_asset_output_port_requests,
                    data_product_role_requests,
                ),
                key=lambda action: (action.requested_on is None, action.requested_on),
            )
        )

    def get_groups(self, user_id: UUID) -> Sequence[GroupGet]:
        ensure_user_exists(user_id, self.db)

        return self.db.scalars(
            select(Group)
            .join(
                GroupMembership,
                GroupMembership.group_id == Group.id,
            )
            .where(GroupMembership.member_identity_id == user_id)
            .order_by(asc(Group.display_name), asc(Group.external_id))
        ).all()

    def _deactivate(self, users: Sequence[UserModel], actor: User) -> None:
        if any(user.id == actor.id for user in users):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "You cannot deactivate yourself"
            )
        if any(user.email == SYSTEM_ACCOUNT for user in users):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "The system account cannot be deactivated"
            )
        if any(user.can_become_admin for user in users):
            self._ensure_another_user_can_become_admin({user.id for user in users})
        now = datetime.now(tz=timezone.utc)
        for user in users:
            if user.deactivated_at is None:
                user.deactivated_at = now
        self.db.flush()

    def _ensure_another_user_can_become_admin(self, user_ids: set[UUID]) -> None:
        if not self._lock_users_who_can_become_admin() - user_ids:
            raise ValueError("At least one user must be able to become admin.")

    def _lock_users_who_can_become_admin(self) -> set[UUID]:
        users = UserModel.__table__
        return set(
            self.db.scalars(
                select(users.c.id)
                .where(users.c.can_become_admin, users.c.deactivated_at.is_(None))
                .order_by(users.c.id)
                .with_for_update()
            )
        )
