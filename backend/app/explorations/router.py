from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from fastapi.responses import Response
from pydantic.json_schema import SkipJsonSchema

from app.abstract_data_product.schema_response import AbstractDataProductInputPort
from app.configuration.allowed_consumers.service import (
    OUTPUT_PORT_NOT_ALLOWED_FOR_DATA_PRODUCTS_ERROR,
)
from app.core.auth.auth import AuthenticatedUser
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import DomainResolver, EmptyResolver
from app.core.errors.router_responses import process_errors_as_route_responses
from app.database.deps import DbSession
from app.explorations.schema_request import (
    CreateExplorationRequest,
    CreateExplorationRequestWithInputPorts,
    RequestInputPortsForExplorationRequest,
)
from app.explorations.schema_response import (
    CancelInputPortForExplorationResponse,
    CreateExplorationResponse,
    GetExplorationInputPortsResponse,
    GetExplorationResponse,
    GetExplorationsResponse,
    RenewInputPortForExplorationResponse,
    RequestInputPortsForExplorationResponse,
    RevokeInputPortForExplorationResponse,
)
from app.explorations.service import ExplorationService
from app.shared.schema import FinalizerRequest

route = "/v2/explorations"
router = APIRouter(tags=["Explorations"], prefix=route)

_input_ports_responses = process_errors_as_route_responses(
    [OUTPUT_PORT_NOT_ALLOWED_FOR_DATA_PRODUCTS_ERROR]
)


@router.get("", response_model=GetExplorationsResponse)
def get_explorations(
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
    filter_to_user_with_assigment: Annotated[
        UUID | SkipJsonSchema[None], Query()
    ] = None,
):
    return {
        "explorations": exploration_service.get_explorations(
            filter_to_user_with_assigment
        )
    }


@router.post(
    "",
    response_model=CreateExplorationResponse,
    responses=_input_ports_responses,
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DOMAIN__CREATE_EXPLORATION,
                DomainResolver,
                object_id="domain_id",
            )
        )
    ],
)
def create_exploration(
    request: CreateExplorationRequestWithInputPorts,
    background_tasks: BackgroundTasks,
    authenticated_user: AuthenticatedUser,
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
):
    created_exploration = exploration_service.create_exploration(
        CreateExplorationRequest(**request.model_dump(exclude={"input_ports"})),
        authenticated_user,
    )
    if request.input_ports:
        input_ports = exploration_service.request_input_ports(
            created_exploration.id,
            request.input_ports.output_ports,
            request.input_ports.justification,
            actor=authenticated_user,
        )
        exploration_service.send_input_port_requested_emails_to_output_port_owners(
            input_ports,
            background_tasks,
            authenticated_user,
        )
    return created_exploration


@router.get("/{id}", response_model=GetExplorationResponse)
def get_exploration(
    id: UUID,
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
    authenticated_user: AuthenticatedUser,
):
    return exploration_service.get_exploration(id, authenticated_user)


@router.get("/{id}/input_ports", response_model=GetExplorationInputPortsResponse)
def get_exploration_input_ports(
    id: UUID,
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
):
    return GetExplorationInputPortsResponse(
        input_ports=[
            AbstractDataProductInputPort.model_validate(ip)
            for ip in exploration_service.get_input_ports(id)
        ]
    )


@router.post(
    "/{id}/input_ports",
    response_model=RequestInputPortsForExplorationResponse,
    responses=_input_ports_responses,
)
def request_input_ports_for_exploration(
    id: UUID,
    request: RequestInputPortsForExplorationRequest,
    background_tasks: BackgroundTasks,
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
    authenticated_user: AuthenticatedUser,
):
    exploration_service.ensure_owner(id, authenticated_user)

    input_ports = exploration_service.request_input_ports(
        id,
        request.output_ports,
        request.justification,
        actor=authenticated_user,
    )
    exploration_service.send_input_port_requested_emails_to_output_port_owners(
        input_ports, background_tasks, authenticated_user
    )
    return RequestInputPortsForExplorationResponse(
        input_port_ids=[ip.id for ip in input_ports]
    )


@router.post(
    "/{id}/input_ports/{output_port_id}/renew", responses=_input_ports_responses
)
def renew_input_port_for_exploration(
    id: UUID,
    output_port_id: UUID,
    background_tasks: BackgroundTasks,
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
    authenticated_user: AuthenticatedUser,
) -> RenewInputPortForExplorationResponse:
    exploration_service.ensure_owner(id, authenticated_user)

    input_port = exploration_service.renew_input_port(
        id, output_port_id, actor=authenticated_user
    )
    exploration_service.send_input_port_requested_emails_to_output_port_owners(
        [input_port], background_tasks, authenticated_user
    )
    return RenewInputPortForExplorationResponse(input_port_id=input_port.id)


@router.post("/{id}/input_ports/{output_port_id}/revoke")
def revoke_input_port_for_exploration(
    id: UUID,
    output_port_id: UUID,
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
    authenticated_user: AuthenticatedUser,
) -> RevokeInputPortForExplorationResponse:
    exploration_service.ensure_owner(id, authenticated_user)

    input_port = exploration_service.revoke_input_port(
        id, output_port_id, actor=authenticated_user
    )
    return RevokeInputPortForExplorationResponse(input_port_id=input_port.id)


@router.post("/{id}/input_ports/{output_port_id}/cancel")
def cancel_input_port_for_exploration(
    id: UUID,
    output_port_id: UUID,
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
    authenticated_user: AuthenticatedUser,
) -> CancelInputPortForExplorationResponse:
    if not exploration_service.is_pending_requester(
        id, output_port_id, authenticated_user.id
    ):
        exploration_service.ensure_owner(id, authenticated_user)
    input_port = exploration_service.cancel_input_port_request(
        id, output_port_id, actor=authenticated_user
    )
    return CancelInputPortForExplorationResponse(input_port_id=input_port.id)


@router.delete(
    "/{id}/input_ports/{output_port_id}",
)
def remove_input_port_for_exploration(
    id: UUID,
    output_port_id: UUID,
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
    authenticated_user: AuthenticatedUser,
) -> None:
    exploration_service.ensure_owner(id, authenticated_user)
    exploration_service.remove_input_port(id, output_port_id)


@router.delete(
    "/{id}",
    responses={
        200: {"description": "Exploration deleted"},
        202: {"description": "Exploration marked for deletion, waiting for finalizers"},
        404: {
            "description": "Exploration not found",
            "content": {
                "application/json": {"example": {"detail": "Exploration id not found"}}
            },
        },
    },
)
def remove_exploration(
    id: UUID,
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
    authenticated_user: AuthenticatedUser,
) -> None:
    exploration_service.ensure_owner(id, authenticated_user)
    can_delete = exploration_service.mark_for_deletion(id)
    if can_delete:
        exploration_service.remove_exploration(id)
    else:
        return Response(status_code=status.HTTP_202_ACCEPTED)


@router.post(
    "/{id}/finalizers",
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__MANAGE_FINALIZERS, EmptyResolver))
    ],
)
def add_exploration_finalizer(
    id: UUID,
    request: FinalizerRequest,
    exploration_service: Annotated[ExplorationService, Depends(ExplorationService)],
) -> None:
    exploration_service.add_finalizer(id, request.finalizer)


@router.delete(
    "/{id}/finalizers/{finalizer}",
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__MANAGE_FINALIZERS, EmptyResolver))
    ],
)
def remove_exploration_finalizer(
    id: UUID,
    finalizer: str,
    db: DbSession,
) -> None:
    service = ExplorationService(db)
    should_delete = service.remove_finalizer(id, finalizer)
    if should_delete:
        service.remove_exploration(id)
