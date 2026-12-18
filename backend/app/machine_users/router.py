from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.core.authz import Action, Authorization, DataProductResolver
from app.core.authz.resolvers import EmptyResolver
from app.database.deps import DbSession
from app.identities.schema_request import (
    IdentityBatchCreateRequest,
    IdentityBatchDeleteRequest,
)
from app.identities.schema_response import IdentityBatchCreateResponse
from app.machine_users.schema_request import (
    MachineUserCreate,
    MachineUserUpdate,
    ScopedMachineUserCreate,
)
from app.machine_users.schema_response import (
    MachineUserCreateResponse,
    MachineUserGet,
    MachineUsersGetResponse,
    MachineUserUpdateResponse,
    ScopedMachineUsersGetResponse,
    ScopedMachineUserTokenResponse,
)
from app.machine_users.service import MachineUserService, ScopedMachineUserService

router = APIRouter(
    tags=["Machine Users"],
    prefix="/v2/machine-users",
)


@router.get("")
def get_machine_users(
    db: DbSession,
) -> MachineUsersGetResponse:
    return MachineUsersGetResponse(
        machine_users=MachineUserService(db).get_machine_users(),
    )


@router.get(
    "/{id}",
    responses={
        404: {
            "description": "Machine user not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required machine user does not exist"}
                }
            },
        }
    },
)
def get_machine_user(
    id: UUID,
    db: DbSession,
) -> MachineUserGet:
    return MachineUserService(db).get_machine_user(id)


@router.post(
    "",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.GLOBAL__CREATE_MACHINE_USER,
                EmptyResolver,
            )
        ),
    ],
    responses={
        400: {
            "description": "Machine user external ID already exists",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "A machine user with this external ID already exists."
                    }
                }
            },
        },
    },
)
def create_machine_user(
    machine_user: MachineUserCreate,
    db: DbSession,
) -> MachineUserCreateResponse:
    return MachineUserService(db).create_machine_user(machine_user)


@router.put(
    "/{id}",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.GLOBAL__UPDATE_MACHINE_USER,
                EmptyResolver,
            )
        ),
    ],
    responses={
        404: {
            "description": "Machine user not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required machine user does not exist"}
                }
            },
        }
    },
)
def update_machine_user(
    id: UUID,
    machine_user: MachineUserUpdate,
    db: DbSession,
) -> MachineUserUpdateResponse:
    return MachineUserService(db).update_machine_user(id, machine_user)


@router.post(
    "/batch",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.GLOBAL__CREATE_MACHINE_USER,
                EmptyResolver,
            )
        ),
    ],
)
def create_machine_users_batch(
    request: IdentityBatchCreateRequest[MachineUserCreate],
    db: DbSession,
) -> IdentityBatchCreateResponse:
    return MachineUserService(db).create_machine_users_batch(request.items)


@router.delete(
    "/batch",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.GLOBAL__DELETE_MACHINE_USER,
                EmptyResolver,
            )
        ),
    ],
)
def delete_machine_users_batch(
    request: IdentityBatchDeleteRequest,
    db: DbSession,
) -> None:
    MachineUserService(db).delete_machine_users_batch(request.ids)


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.GLOBAL__DELETE_MACHINE_USER,
                EmptyResolver,
            )
        ),
    ],
    responses={
        404: {
            "description": "Machine user not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required machine user does not exist"}
                }
            },
        }
    },
)
def delete_machine_user(
    id: UUID,
    db: DbSession,
) -> None:
    MachineUserService(db).delete_machine_user(id)


data_product_router = APIRouter(
    tags=["Machine Users"],
    prefix="/v2/data_products/{id}/machine-users",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DATA_PRODUCT__MANAGE_MACHINE_USERS,
                DataProductResolver,
            )
        ),
    ],
)

_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {
        "description": "Data Product or machine user not found",
        "content": {
            "application/json": {
                "example": {"detail": "Required machine user does not exist"}
            }
        },
    }
}


@data_product_router.get("", responses=_NOT_FOUND)
def get_data_product_machine_users(
    id: UUID,
    db: DbSession,
) -> ScopedMachineUsersGetResponse:
    return ScopedMachineUserService(db).get_machine_users(id)


@data_product_router.post("", responses=_NOT_FOUND)
def create_data_product_machine_user(
    id: UUID,
    machine_user: ScopedMachineUserCreate,
    db: DbSession,
) -> ScopedMachineUserTokenResponse:
    return ScopedMachineUserService(db).create_machine_user(id, machine_user)


@data_product_router.post("/{machine_user_id}/rotate", responses=_NOT_FOUND)
def rotate_data_product_machine_user_token(
    id: UUID,
    machine_user_id: UUID,
    db: DbSession,
) -> ScopedMachineUserTokenResponse:
    return ScopedMachineUserService(db).rotate_token(id, machine_user_id)


@data_product_router.post(
    "/{machine_user_id}/revoke",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_NOT_FOUND,
)
def revoke_data_product_machine_user_token(
    id: UUID,
    machine_user_id: UUID,
    db: DbSession,
) -> None:
    ScopedMachineUserService(db).revoke_token(id, machine_user_id)


@data_product_router.delete(
    "/{machine_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_NOT_FOUND,
)
def delete_data_product_machine_user(
    id: UUID,
    machine_user_id: UUID,
    db: DbSession,
) -> None:
    ScopedMachineUserService(db).delete_machine_user(id, machine_user_id)
