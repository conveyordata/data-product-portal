from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app.configuration.allowed_consumers.service import (
    OUTPUT_PORT_NOT_ALLOWED_FOR_IDENTITIES_ERROR,
)
from app.core.auth.auth import AuthenticatedUser
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import EmptyResolver
from app.core.errors.router_responses import process_errors_as_route_responses
from app.database.deps import DbSession
from app.groups.model import ensure_group_exists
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
    RequestInputPortsForIdentityRequest,
)
from app.identities.schema_response import (
    CancelInputPortForIdentityResponse,
    GetInputPortsForIdentityResponse,
    IdentityBatchCreateResponse,
    IdentityInputPort,
    RequestInputPortsForIdentityResponse,
)
from app.identities.service import (
    INVITE_ONLY_ERROR,
    NOT_YOUR_PENDING_REQUEST_ERROR,
    IdentityService,
)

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


@router.get(
    "/{id}/input_ports",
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
def get_input_ports_for_group(
    id: UUID, db: DbSession
) -> GetInputPortsForIdentityResponse:
    ensure_group_exists(id, db)
    return GetInputPortsForIdentityResponse(
        input_ports=[
            IdentityInputPort.model_validate(input_port)
            for input_port in IdentityService(db).get_input_ports(id)
        ]
    )


@router.post(
    "/{id}/input_ports",
    responses=process_errors_as_route_responses(
        [
            INVITE_ONLY_ERROR,
            HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Output Port not found"
            ),
            OUTPUT_PORT_NOT_ALLOWED_FOR_IDENTITIES_ERROR,
        ]
    ),
)
def request_input_ports_for_group(
    id: UUID,
    body: RequestInputPortsForIdentityRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> RequestInputPortsForIdentityResponse:
    input_ports = IdentityService(db).request_input_ports(
        ensure_group_exists(id, db),
        body.output_ports,
        body.justification,
        background_tasks,
        actor=authenticated_user,
    )
    return RequestInputPortsForIdentityResponse(
        input_port_ids=[input_port.id for input_port in input_ports]
    )


@router.post(
    "/{id}/input_ports/{output_port_id}/cancel",
    responses=process_errors_as_route_responses([NOT_YOUR_PENDING_REQUEST_ERROR]),
)
def cancel_input_port_for_group(
    id: UUID,
    output_port_id: UUID,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> CancelInputPortForIdentityResponse:
    input_port = IdentityService(db).cancel_input_port_request(
        ensure_group_exists(id, db), output_port_id, actor=authenticated_user
    )
    return CancelInputPortForIdentityResponse(input_port_id=input_port.id)
