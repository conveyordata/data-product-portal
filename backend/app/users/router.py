from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.configuration.allowed_consumers.service import (
    OUTPUT_PORT_NOT_ALLOWED_FOR_IDENTITIES_ERROR,
)
from app.core.auth.auth import (
    USER_DEACTIVATED_ERROR,
    AuthenticatedUser,
    authorize_user,
)
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import EmptyResolver
from app.core.errors.router_responses import process_errors_as_route_responses
from app.database.deps import DbSession
from app.groups.schema_response import GroupsGetResponse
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
from app.users.model import User as UserModel
from app.users.model import ensure_user_exists
from app.users.schema import User
from app.users.schema_request import UserCreate
from app.users.schema_response import (
    GetUsersResponse,
    MyRequestsResponse,
    PendingActionResponse,
    UserCreateResponse,
)
from app.users.service import UserService

router = APIRouter(tags=["Users"], prefix="/v2/users")


@router.get("")
def get_users(
    db: DbSession,
    include_deactivated: Annotated[
        bool, Query(description="Also return deactivated users")
    ] = False,
) -> GetUsersResponse:
    return GetUsersResponse(users=UserService(db).get_users(include_deactivated))


@router.post(
    "",
    responses={
        200: {
            "description": "User successfully created",
            "content": {
                "application/json": {"example": {"id": "random id of the new user"}}
            },
        },
    },
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__CREATE_USER, EmptyResolver)),
    ],
)
def create_user(user: UserCreate, db: DbSession) -> UserCreateResponse:
    return UserService(db).create_user(user)


@router.post(
    "/batch",
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__CREATE_USER, EmptyResolver)),
    ],
)
def create_users_batch(
    request: IdentityBatchCreateRequest[UserCreate],
    db: DbSession,
) -> IdentityBatchCreateResponse:
    return UserService(db).create_users_batch(request.items)


@router.delete(
    "/batch",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__DELETE_USER, EmptyResolver)),
    ],
)
def remove_users_batch(
    request: IdentityBatchDeleteRequest,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    UserService(db).remove_users_batch(request.ids, authenticated_user)


@router.get(
    "/current",
    responses=process_errors_as_route_responses([USER_DEACTIVATED_ERROR]),
)
def get_current_user(
    authorized_user: Annotated[UserModel, Depends(authorize_user)],
) -> User:
    return authorized_user


@router.get("/current/groups")
def get_current_user_groups(
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> GroupsGetResponse:
    return GroupsGetResponse(groups=UserService(db).get_groups(authenticated_user.id))


@router.get("/current/my_requests")
def get_user_requests(
    db: DbSession,
    authenticated_user: AuthenticatedUser,
    hide_old_inactive: Annotated[
        bool, Query(description="Filter out inactive requests older than 30 days")
    ] = True,
) -> MyRequestsResponse:
    return UserService(db).get_user_requests(authenticated_user, hide_old_inactive)


@router.get("/current/pending_actions")
def get_user_pending_actions(
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> PendingActionResponse:
    return UserService(db).get_user_pending_actions(authenticated_user)


@router.post("/current/seen_tour")
def mark_tour_as_seen(
    db: DbSession,
    user: AuthenticatedUser,
) -> None:
    UserService(db).mark_tour_as_seen(user.id)


@router.get(
    "/{id}/groups",
    responses={
        404: {
            "description": "User not found",
            "content": {"application/json": {"example": {"detail": "User not found"}}},
        }
    },
)
def get_user_groups(
    id: UUID,
    db: DbSession,
) -> GroupsGetResponse:
    return GroupsGetResponse(groups=UserService(db).get_groups(id))


@router.delete(
    "/{id}",
    responses={
        404: {
            "description": "User not found",
            "content": {"application/json": {"example": {"detail": "User not found"}}},
        }
    },
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__DELETE_USER, EmptyResolver)),
    ],
)
def remove_user(id: UUID, db: DbSession, authenticated_user: AuthenticatedUser) -> None:
    UserService(db).remove_user(id, authenticated_user)


@router.post(
    "/{id}/reactivate",
    responses={
        404: {
            "description": "User not found",
            "content": {"application/json": {"example": {"detail": "User not found"}}},
        }
    },
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__CREATE_USER, EmptyResolver)),
    ],
)
def reactivate_user(id: UUID, db: DbSession) -> None:
    UserService(db).reactivate_user(id)


@router.get(
    "/{id}/input_ports",
    responses={
        404: {
            "description": "User not found",
            "content": {"application/json": {"example": {"detail": "User not found"}}},
        }
    },
)
def get_input_ports_for_user(
    id: UUID, db: DbSession
) -> GetInputPortsForIdentityResponse:
    ensure_user_exists(id, db)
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
def request_input_ports_for_user(
    id: UUID,
    body: RequestInputPortsForIdentityRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> RequestInputPortsForIdentityResponse:
    input_ports = IdentityService(db).request_input_ports(
        ensure_user_exists(id, db),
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
def cancel_input_port_for_user(
    id: UUID,
    output_port_id: UUID,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> CancelInputPortForIdentityResponse:
    input_port = IdentityService(db).cancel_input_port_request(
        ensure_user_exists(id, db), output_port_id, actor=authenticated_user
    )
    return CancelInputPortForIdentityResponse(input_port_id=input_port.id)
