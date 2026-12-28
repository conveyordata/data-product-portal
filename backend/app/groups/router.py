from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.core.auth.auth import AuthenticatedUser
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import EmptyResolver
from app.database.deps import DbSession
from app.groups.schema_request import (
    GroupCreate,
    GroupMembersAdd,
    GroupMembersRemove,
    GroupMembersReplace,
    GroupUpdate,
)
from app.groups.schema_response import (
    GroupCreateResponse,
    GroupGet,
    GroupMembershipsGetResponse,
    GroupsGetResponse,
    GroupUpdateResponse,
)
from app.groups.service import GroupService
from app.identities.schema_request import (
    IdentityBatchCreateRequest,
    IdentityBatchDeleteRequest,
)
from app.identities.schema_response import IdentityBatchCreateResponse

router = APIRouter(tags=["Groups"], prefix="/v2/groups")


@router.get("")
def get_groups(
    db: DbSession,
) -> GroupsGetResponse:
    return GroupsGetResponse(groups=GroupService(db).get_groups())


@router.get(
    "/{id}",
    responses={
        404: {
            "description": "Group not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required group does not exist"}
                }
            },
        }
    },
)
def get_group(
    id: UUID,
    db: DbSession,
) -> GroupGet:
    return GroupService(db).get_group(id)


@router.post(
    "",
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__CREATE_GROUP, EmptyResolver)),
    ],
    responses={
        400: {
            "description": "Group external ID already exists",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "A group with this external ID already exists."
                    }
                }
            },
        },
        404: {
            "description": "Group not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required group does not exist"}
                }
            },
        },
    },
)
def create_group(
    group: GroupCreate,
    db: DbSession,
) -> GroupCreateResponse:
    return GroupService(db).create_group(group)


@router.put(
    "/{id}",
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__UPDATE_GROUP, EmptyResolver)),
    ],
    responses={
        404: {
            "description": "Group not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required group does not exist"}
                }
            },
        }
    },
)
def update_group(
    id: UUID,
    group: GroupUpdate,
    db: DbSession,
) -> GroupUpdateResponse:
    return GroupService(db).update_group(id, group)


@router.post(
    "/batch",
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__CREATE_GROUP, EmptyResolver)),
    ],
)
def create_groups_batch(
    request: IdentityBatchCreateRequest[GroupCreate],
    db: DbSession,
) -> IdentityBatchCreateResponse:
    return GroupService(db).create_groups_batch(request.items)


@router.delete(
    "/batch",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__DELETE_GROUP, EmptyResolver)),
    ],
)
def delete_groups_batch(
    request: IdentityBatchDeleteRequest,
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    GroupService(db).delete_groups_batch(request.ids, actor=user)


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__DELETE_GROUP, EmptyResolver)),
    ],
    responses={
        404: {
            "description": "Group not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required group does not exist"}
                }
            },
        }
    },
)
def delete_group(
    id: UUID,
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    GroupService(db).delete_group(group_id=id, actor=user)


@router.get(
    "/{id}/members",
    responses={
        404: {
            "description": "Group not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required group does not exist"}
                }
            },
        }
    },
)
def get_group_members(
    id: UUID,
    db: DbSession,
) -> GroupMembershipsGetResponse:
    return GroupMembershipsGetResponse(
        members=GroupService(db).get_members(id),
    )


@router.post(
    "/{id}/members",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.GLOBAL__UPDATE_GROUP,
                EmptyResolver,
            )
        ),
    ],
    responses={
        400: {
            "description": "Invalid group member identities",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "All member identities must exist and be users or machine users."
                    }
                }
            },
        },
        404: {
            "description": "Group not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required group does not exist"}
                }
            },
        },
    },
)
def add_group_members(
    id: UUID,
    request: GroupMembersAdd,
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    GroupService(db).add_members(
        group_id=id,
        member_identity_ids=request.member_identity_ids,
        actor=user,
    )


@router.put(
    "/{id}/members",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.GLOBAL__UPDATE_GROUP,
                EmptyResolver,
            )
        ),
    ],
    responses={
        400: {
            "description": "Invalid group member identities",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "All member identities must exist and be users or machine users."
                    }
                }
            },
        },
        404: {
            "description": "Group not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required group does not exist"}
                }
            },
        },
    },
)
def replace_group_members(
    id: UUID,
    request: GroupMembersReplace,
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    GroupService(db).replace_members(
        group_id=id,
        member_identity_ids=request.member_identity_ids,
        actor=user,
    )


@router.delete(
    "/{id}/members",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.GLOBAL__UPDATE_GROUP,
                EmptyResolver,
            )
        ),
    ],
    responses={
        404: {
            "description": "Group not found",
            "content": {
                "application/json": {
                    "example": {"detail": "Required group does not exist"}
                }
            },
        },
    },
)
def remove_group_members(
    id: UUID,
    request: GroupMembersRemove,
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    GroupService(db).remove_members(
        group_id=id,
        member_identity_ids=request.member_identity_ids,
        actor=user,
    )
