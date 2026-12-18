from collections.abc import Sequence
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import asc, select
from sqlalchemy.orm import Session

from app.authorization.sync import AuthorizationSync
from app.data_products.model import ensure_data_product_exists
from app.identities.schema_response import (
    IdentityBatchCreateError,
    IdentityBatchCreateResponse,
)
from app.identities.service import validate_batch_create_items
from app.machine_users.model import MachineUser, ensure_machine_user_exists
from app.machine_users.schema import ScopedMachineUser
from app.machine_users.schema_request import (
    MachineUserCreate,
    MachineUserUpdate,
    ScopedMachineUserCreate,
)
from app.machine_users.schema_response import (
    MachineUserCreateResponse,
    MachineUserGet,
    MachineUserUpdateResponse,
    ScopedMachineUsersGetResponse,
    ScopedMachineUserTokenResponse,
)
from app.machine_users.token import generate_token, hash_token


class MachineUserService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_machine_users(self) -> Sequence[MachineUserGet]:
        return self.db.scalars(
            select(MachineUser).order_by(
                asc(MachineUser.display_name),
                asc(MachineUser.external_id),
            )
        ).all()

    def get_machine_user(self, machine_user_id: UUID) -> MachineUserGet:
        return ensure_machine_user_exists(machine_user_id, self.db)

    def create_machine_user(
        self,
        machine_user: MachineUserCreate,
    ) -> MachineUserCreateResponse:
        self._ensure_external_id_available(machine_user.external_id)

        machine_user_model = MachineUser(
            **machine_user.parse_pydantic_schema(),
        )
        self.db.add(machine_user_model)
        self.db.flush()

        return MachineUserCreateResponse(id=machine_user_model.id)

    def create_machine_users_batch(
        self,
        items: list[Any],
    ) -> IdentityBatchCreateResponse:
        validated_machine_users, errors = validate_batch_create_items(
            items,
            MachineUserCreate,
        )

        external_ids = {
            machine_user.external_id for machine_user in validated_machine_users
        }

        unavailable_external_ids: set[str] = (
            set(
                self.db.scalars(
                    select(MachineUser.external_id).where(
                        MachineUser.external_id.in_(external_ids)
                    )
                ).all()
            )
            if external_ids
            else set()
        )

        machine_users: list[MachineUser] = []
        for machine_user in validated_machine_users:
            if machine_user.external_id in unavailable_external_ids:
                errors.append(
                    IdentityBatchCreateError(
                        item=machine_user,
                        errors=["A machine user with this external ID already exists."],
                    )
                )
                continue

            # Reserve the ID so later duplicates in this request are rejected.
            unavailable_external_ids.add(machine_user.external_id)
            machine_users.append(MachineUser(**machine_user.parse_pydantic_schema()))

        self.db.add_all(machine_users)
        self.db.flush()

        return IdentityBatchCreateResponse(
            ids=[machine_user.id for machine_user in machine_users],
            errors=errors,
        )

    def update_machine_user(
        self,
        machine_user_id: UUID,
        machine_user: MachineUserUpdate,
    ) -> MachineUserUpdateResponse:
        current_machine_user = ensure_machine_user_exists(
            machine_user_id,
            self.db,
        )

        current_machine_user.display_name = machine_user.display_name
        self.db.flush()

        return MachineUserUpdateResponse(id=current_machine_user.id)

    def delete_machine_user(self, machine_user_id: UUID) -> None:
        machine_user = ensure_machine_user_exists(machine_user_id, self.db)
        self.db.delete(machine_user)
        AuthorizationSync(self.db).invalidate(machine_user)

    def delete_machine_users_batch(self, ids: list[UUID]) -> None:
        """Marks for deletion all machine users with the given ids"""
        machine_users = self.db.scalars(
            select(MachineUser).where(MachineUser.id.in_(ids))
        ).all()

        for machine_user in machine_users:
            self.db.delete(machine_user)

        AuthorizationSync(self.db).invalidate(*machine_users)

    def _ensure_external_id_available(self, external_id: str) -> None:
        existing_id = self.db.scalar(
            select(MachineUser.id).where(
                MachineUser.external_id == external_id,
            )
        )
        if existing_id is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A machine user with this external ID already exists.",
            )


class ScopedMachineUserService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_machine_users(self, data_product_id: UUID) -> ScopedMachineUsersGetResponse:
        ensure_data_product_exists(data_product_id, self.db)
        machine_users = self.db.scalars(
            select(MachineUser)
            .where(MachineUser.data_product_id == data_product_id)
            .order_by(asc(MachineUser.display_name), asc(MachineUser.external_id))
        ).all()
        return ScopedMachineUsersGetResponse(
            machine_users=[
                ScopedMachineUser(
                    id=machine_user.id,
                    external_id=machine_user.external_id,
                    display_name=machine_user.display_name,
                    data_product_id=data_product_id,
                    has_token=machine_user.token_hash is not None,
                )
                for machine_user in machine_users
            ]
        )

    def create_machine_user(
        self, data_product_id: UUID, request: ScopedMachineUserCreate
    ) -> ScopedMachineUserTokenResponse:
        ensure_data_product_exists(data_product_id, self.db)
        token = generate_token()
        machine_user = MachineUser(
            external_id=f"data-product-{data_product_id}-{uuid4()}",
            display_name=request.display_name,
            data_product_id=data_product_id,
            token_hash=hash_token(token),
        )
        self.db.add(machine_user)
        AuthorizationSync(self.db).invalidate(machine_user)
        return ScopedMachineUserTokenResponse(id=machine_user.id, token=token)

    def rotate_token(
        self, data_product_id: UUID, machine_user_id: UUID
    ) -> ScopedMachineUserTokenResponse:
        machine_user = self._get_locked(data_product_id, machine_user_id)
        token = generate_token()
        machine_user.token_hash = hash_token(token)
        self.db.flush()
        return ScopedMachineUserTokenResponse(id=machine_user.id, token=token)

    def revoke_token(self, data_product_id: UUID, machine_user_id: UUID) -> None:
        machine_user = self._get_locked(data_product_id, machine_user_id)
        machine_user.token_hash = None
        self.db.flush()

    def delete_machine_user(self, data_product_id: UUID, machine_user_id: UUID) -> None:
        machine_user = self._get_locked(data_product_id, machine_user_id)
        self.db.delete(machine_user)
        AuthorizationSync(self.db).invalidate(machine_user)

    def delete_machine_users_of(self, data_product_id: UUID) -> Sequence[MachineUser]:
        machine_users = self.db.scalars(
            select(MachineUser).where(MachineUser.data_product_id == data_product_id)
        ).all()
        for machine_user in machine_users:
            self.db.delete(machine_user)
        self.db.flush()
        return machine_users

    def _get_locked(self, data_product_id: UUID, machine_user_id: UUID) -> MachineUser:
        machine_user = self.db.scalar(
            select(MachineUser)
            .where(
                MachineUser.id == machine_user_id,
                MachineUser.data_product_id == data_product_id,
            )
            .with_for_update()
        )
        if machine_user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Required machine user does not exist",
            )
        return machine_user
