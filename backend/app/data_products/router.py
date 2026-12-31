from typing import Any, Sequence
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    status,
)
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.abstract_data_product.authorization import PendingRequester
from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.abstract_data_product.input_ports.model import InputPort
from app.abstract_data_product.schema_response import AbstractDataProductInputPort
from app.authorization.role_assignments.data_product.schema import (
    UpdateDataProductRoleAssignment,
)
from app.authorization.role_assignments.data_product.service import (
    RoleAssignmentService,
)
from app.authorization.role_assignments.enums import AssignmentFilter, DecisionStatus
from app.authorization.roles.schema import Prototype, Scope
from app.authorization.roles.service import RoleService
from app.configuration.allowed_consumers.service import (
    OUTPUT_PORT_NOT_ALLOWED_FOR_DATA_PRODUCTS_ERROR,
)
from app.configuration.data_product_settings.service import DataProductSettingService
from app.core.auth.auth import AuthenticatedUser
from app.core.authz import Action, Authorization, DataProductResolver
from app.core.authz.resolvers import DomainResolver, EmptyResolver
from app.core.errors.router_responses import process_errors_as_route_responses
from app.data_products.schema_request import (
    DataProductAboutUpdate,
    DataProductCreate,
    DataProductDomainUpdate,
    DataProductStatusUpdate,
    DataProductUpdate,
    DataProductUsageUpdate,
    RequestInputPortsForDataProductRequest,
)
from app.data_products.schema_response import (
    CancelInputPortForDataProductResponse,
    CreateDataProductResponse,
    GetDataProductInputPortsResponse,
    GetDataProductResponse,
    GetDataProductRolledUpTagsResponse,
    GetDataProductSettingsResponse,
    GetDataProductsResponse,
    GetDataProductsResponseItem,
    RenewInputPortForDataProductResponse,
    RequestInputPortsForDataProductResponse,
    RevokeInputPortForDataProductResponse,
    UpdateDataProductResponse,
)
from app.data_products.service import DataProductService
from app.data_products.technical_assets.schema_response import (
    INVALID_ENVIRONMENT_CONFIGURATION_RESPONSE,
)
from app.database.deps import DbSession
from app.events.enums import EventEntityType, EventType
from app.events.schema import CreateEvent
from app.events.schema_response import (
    GetEventHistoryResponse,
    GetEventHistoryResponseItem,
)
from app.events.service import EventService
from app.graph.graph import Graph
from app.shared.schema import FinalizerRequest
from app.users.model import User as UserModel
from app.users.notifications.service import NotificationService

router = APIRouter(tags=["Data Products"], prefix="/v2/data_products")


@router.post(
    "",
    responses={
        404: {
            "description": "Owner not found",
            "content": {
                "application/json": {
                    "example": {"detail": "User id for owner not found"}
                }
            },
        },
    },
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DOMAIN__CREATE_DATA_PRODUCT,
                DomainResolver,
                object_id="domain_id",
            )
        ),
    ],
)
def create_data_product(
    data_product: DataProductCreate,
    background_tasks: BackgroundTasks,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> CreateDataProductResponse:
    created_data_product = DataProductService(db).create_data_product(data_product)
    created_id = created_data_product.id
    owners = data_product.owners
    _assign_owner_role_assignments(
        created_id,
        owners=owners,
        db=db,
        actor=authenticated_user,
    )

    event_id = EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_CREATED,
            subject_id=created_id,
            subject_type=EventEntityType.DATA_PRODUCT,
            actor_id=authenticated_user.id,
        ),
    )
    NotificationService(db).create_data_product_notifications(
        data_product_id=created_id,
        event_id=event_id,
    )
    if data_product.input_ports is not None:
        request_input_ports_for_data_product(
            created_id,
            data_product.input_ports,
            background_tasks=background_tasks,
            authenticated_user=authenticated_user,
            db=db,
        )
    return CreateDataProductResponse(id=created_id)


def _assign_owner_role_assignments(
    data_product_id: UUID, owners: Sequence[UUID], db: Session, actor: UserModel
) -> None:
    owner_role = RoleService(db).find_prototype(Scope.DATA_PRODUCT, Prototype.OWNER)

    assignment_service = RoleAssignmentService(db)
    for owner_id in owners:
        response = assignment_service.create_assignment(
            data_product_id,
            identity_id=owner_id,
            role_id=owner_role.id,
            actor=actor,
        )
        assignment_service.update_assignment(
            UpdateDataProductRoleAssignment(
                id=response.id, decision=DecisionStatus.APPROVED
            ),
            actor=actor,
        )

        EventService(db).create_event(
            CreateEvent(
                name=EventType.DATA_PRODUCT_ROLE_ASSIGNMENT_CREATED,
                subject_id=response.data_product_id,
                subject_type=EventEntityType.DATA_PRODUCT,
                target_id=response.identity_id,
                target_type=EventEntityType.IDENTITY,
                actor_id=actor.id,
            )
        )


@router.delete(
    "/{id}",
    responses={
        200: {"description": "Data Product deleted"},
        202: {
            "description": "Data Product marked for deletion, waiting for finalizers"
        },
        404: {
            "description": "Data Product not found",
            "content": {
                "application/json": {"example": {"detail": "Data Product id not found"}}
            },
        },
    },
    dependencies=[
        Depends(
            Authorization.enforce(Action.DATA_PRODUCT__DELETE, DataProductResolver)
        ),
    ],
)
def remove_data_product(
    id: UUID,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    service = DataProductService(db)
    can_delete = service.mark_for_deletion(id)
    if not can_delete:
        return Response(status_code=status.HTTP_202_ACCEPTED)
    _do_delete_data_product(id, db, authenticated_user)


def _do_delete_data_product(
    id: UUID,
    db: Session,
    authenticated_user: UserModel,
) -> None:
    data_product = DataProductService(db).remove_data_product(id)
    event_id = EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_REMOVED,
            actor_id=authenticated_user.id,
            subject_id=data_product.id,
            subject_type=EventEntityType.DATA_PRODUCT,
            deleted_subject_identifier=data_product.name,
        ),
    )
    NotificationService(db).create_data_product_notifications(
        data_product_id=data_product.id, event_id=event_id
    )


@router.post(
    "/{id}/finalizers",
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__MANAGE_FINALIZERS, EmptyResolver)),
    ],
)
def add_data_product_finalizer(
    id: UUID,
    request: FinalizerRequest,
    db: DbSession,
) -> None:
    DataProductService(db).add_finalizer(id, request.finalizer)


@router.delete(
    "/{id}/finalizers/{finalizer}",
    dependencies=[
        Depends(Authorization.enforce(Action.GLOBAL__MANAGE_FINALIZERS, EmptyResolver)),
    ],
)
def remove_data_product_finalizer(
    id: UUID,
    finalizer: str,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    should_delete = DataProductService(db).remove_finalizer(id, finalizer)
    if should_delete:
        _do_delete_data_product(id, db, authenticated_user)


@router.put(
    "/{id}",
    responses={
        404: {
            "description": "Data Product not found",
            "content": {
                "application/json": {"example": {"detail": "Data Product id not found"}}
            },
        },
        400: INVALID_ENVIRONMENT_CONFIGURATION_RESPONSE,
    },
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DATA_PRODUCT__UPDATE_PROPERTIES, DataProductResolver
            )
        ),
    ],
)
def update_data_product(
    id: UUID,
    data_product: DataProductUpdate,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> UpdateDataProductResponse:
    result = DataProductService(db).update_data_product(id, data_product)
    EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_UPDATED,
            subject_id=id,
            subject_type=EventEntityType.DATA_PRODUCT,
            actor_id=authenticated_user.id,
        )
    )
    return result


@router.put(
    "/{id}/domain",
    responses={
        404: {
            "description": "Data Product not found",
            "content": {
                "application/json": {"example": {"detail": "Data Product id not found"}}
            },
        }
    },
    dependencies=[
        Depends(
            Authorization.all_of(
                Authorization.enforce(
                    Action.DATA_PRODUCT__UPDATE_PROPERTIES, DataProductResolver
                ),
                Authorization.enforce(
                    Action.DOMAIN__CREATE_DATA_PRODUCT,
                    DomainResolver,
                    object_id="domain_id",
                ),
            )
        ),
    ],
)
def update_data_product_domain(
    id: UUID,
    data_product: DataProductDomainUpdate,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    if DataProductService(db).update_data_product_domain(id, data_product):
        EventService(db).create_event(
            CreateEvent(
                name=EventType.DATA_PRODUCT_UPDATED,
                subject_id=id,
                subject_type=EventEntityType.DATA_PRODUCT,
                actor_id=authenticated_user.id,
            )
        )


@router.put(
    "/{id}/about",
    responses={
        404: {
            "description": "Data Product not found",
            "content": {
                "application/json": {"example": {"detail": "Data Product id not found"}}
            },
        }
    },
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DATA_PRODUCT__UPDATE_PROPERTIES, DataProductResolver
            )
        ),
    ],
)
def update_data_product_about(
    id: UUID,
    data_product: DataProductAboutUpdate,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    DataProductService(db).update_data_product_about(id, data_product)
    EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_UPDATED,
            subject_id=id,
            subject_type=EventEntityType.DATA_PRODUCT,
            actor_id=authenticated_user.id,
        )
    )


@router.put(
    "/{id}/status",
    responses={
        404: {
            "description": "Data Product not found",
            "content": {
                "application/json": {"example": {"detail": "Data Product id not found"}}
            },
        }
    },
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DATA_PRODUCT__UPDATE_STATUS, DataProductResolver
            )
        ),
    ],
)
def update_data_product_status(
    id: UUID,
    data_product: DataProductStatusUpdate,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    DataProductService(db).update_data_product_status(id, data_product)
    EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_UPDATED,
            subject_id=id,
            subject_type=EventEntityType.DATA_PRODUCT,
            actor_id=authenticated_user.id,
        )
    )


@router.put(
    "/{id}/usage",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DATA_PRODUCT__UPDATE_PROPERTIES, DataProductResolver
            )
        ),
    ],
)
def update_data_product_usage(
    id: UUID,
    usage: DataProductUsageUpdate,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    DataProductService(db).update_data_product_usage(id, usage)
    EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_UPDATED,
            subject_id=id,
            subject_type=EventEntityType.DATA_PRODUCT,
            actor_id=authenticated_user.id,
        )
    )


@router.get(
    "/{id}/graph",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.HIDDEN__DATA_PRODUCT__READ, DataProductResolver
            )
        )
    ],
)
def get_data_product_graph_data(
    id: UUID,
    db: DbSession,
    level: int = 3,
) -> Graph:
    return DataProductService(db).get_graph_data(id, level)


@router.post(
    "/{id}/settings/{setting_id}",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DATA_PRODUCT__UPDATE_SETTINGS, DataProductResolver
            )
        ),
    ],
)
def set_value_for_data_product(
    id: UUID,
    setting_id: UUID,
    value: str,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    DataProductSettingService(db).set_value_for_product(setting_id, id, value)
    EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_SETTING_UPDATED,
            subject_id=id,
            subject_type=EventEntityType.DATA_PRODUCT,
            actor_id=authenticated_user.id,
        )
    )


_input_ports_responses: dict[int | str, dict[str, Any]] = {
    400: {
        "description": "Output port not found",
        "content": {
            "application/json": {"example": {"detail": "Output port not found"}}
        },
    },
    404: {
        "description": "Data Product not found",
        "content": {
            "application/json": {"example": {"detail": "Data Product id not found"}}
        },
    },
}
_input_port_request_responses: dict[int | str, dict[str, Any]] = {
    **_input_ports_responses,
    **process_errors_as_route_responses(
        [OUTPUT_PORT_NOT_ALLOWED_FOR_DATA_PRODUCTS_ERROR]
    ),
}
_input_ports_dependencies = [
    Depends(
        Authorization.enforce(
            Action.DATA_PRODUCT__REQUEST_OUTPUT_PORT_ACCESS,
            DataProductResolver,
        )
    ),
]


def _notify_input_port_links(
    db: Session,
    input_ports: list[InputPort],
    background_tasks: BackgroundTasks,
    authenticated_user: UserModel,
) -> None:
    event_ids = EventService(db).create_events(
        [
            CreateEvent(
                name=(
                    EventType.DATA_PRODUCT_DATASET_LINK_REQUESTED
                    if input_port.pending_request is not None
                    else EventType.DATA_PRODUCT_DATASET_LINK_APPROVED
                ),
                subject_id=input_port.consuming_abstract_data_product_id,
                subject_type=EventEntityType.DATA_PRODUCT,
                target_id=input_port.output_port_id,
                target_type=EventEntityType.OUTPUT_PORT,
                actor_id=authenticated_user.id,
            )
            for input_port in input_ports
        ]
    )
    for input_port, event_id in zip(input_ports, event_ids, strict=True):
        if input_port.pending_request is None:
            NotificationService(db).create_data_product_notifications(
                data_product_id=input_port.consuming_abstract_data_product_id,
                event_id=event_id,
            )

    DataProductService(db).send_input_port_requested_emails_to_output_port_owners(
        input_ports, background_tasks, authenticated_user
    )


@router.post(
    "/{id}/input_ports",
    responses=_input_port_request_responses,
    dependencies=_input_ports_dependencies,
)
def request_input_ports_for_data_product(
    id: UUID,
    body: RequestInputPortsForDataProductRequest,
    background_tasks: BackgroundTasks,
    authenticated_user: AuthenticatedUser,
    db: DbSession,
) -> RequestInputPortsForDataProductResponse:
    input_ports = DataProductService(db).request_input_ports(
        id,
        body.output_ports,
        body.justification,
        actor=authenticated_user,
    )

    _notify_input_port_links(db, input_ports, background_tasks, authenticated_user)

    return RequestInputPortsForDataProductResponse(
        input_port_links=[dataset_link.id for dataset_link in input_ports]
    )


@router.post(
    "/{id}/input_ports/{output_port_id}/renew",
    responses=_input_port_request_responses,
    dependencies=_input_ports_dependencies,
)
def renew_input_port_for_data_product(
    id: UUID,
    output_port_id: UUID,
    background_tasks: BackgroundTasks,
    authenticated_user: AuthenticatedUser,
    db: DbSession,
) -> RenewInputPortForDataProductResponse:
    input_port = DataProductService(db).renew_input_port(
        id, output_port_id, actor=authenticated_user
    )

    _notify_input_port_links(db, [input_port], background_tasks, authenticated_user)

    return RenewInputPortForDataProductResponse(input_port_link=input_port.id)


@router.post(
    "/{id}/input_ports/{output_port_id}/revoke",
    responses=_input_ports_responses,
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS,
                DataProductResolver,
            )
        ),
    ],
)
def revoke_input_port_for_data_product(
    id: UUID,
    output_port_id: UUID,
    authenticated_user: AuthenticatedUser,
    db: DbSession,
) -> RevokeInputPortForDataProductResponse:
    input_port = DataProductService(db).revoke_input_port(
        id, output_port_id, actor=authenticated_user
    )

    event_id = EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_DATASET_LINK_REVOKED,
            subject_id=id,
            subject_type=EventEntityType.DATA_PRODUCT,
            target_id=input_port.output_port_id,
            target_type=EventEntityType.OUTPUT_PORT,
            actor_id=authenticated_user.id,
        ),
    )
    NotificationService(db).create_data_product_notifications(
        data_product_id=id, event_id=event_id
    )

    return RevokeInputPortForDataProductResponse(input_port_link=input_port.id)


@router.get("")
def get_data_products(
    db: DbSession,
    assignment_filter: AssignmentFilter = AssignmentFilter.ALL,
) -> GetDataProductsResponse:
    return GetDataProductsResponse(
        data_products=[
            GetDataProductsResponseItem.model_validate(dp)
            for dp in DataProductService(db).get_data_products(
                assignment_filter=assignment_filter,
            )
        ]
    )


@router.get(
    "/{id}/history",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.HIDDEN__DATA_PRODUCT__READ, DataProductResolver
            )
        )
    ],
)
def get_data_product_event_history(id: UUID, db: DbSession) -> GetEventHistoryResponse:
    return GetEventHistoryResponse(
        events=[
            GetEventHistoryResponseItem.model_validate(event)
            for event in EventService(db).get_history(id, EventEntityType.DATA_PRODUCT)
        ]
    )


@router.get(
    "/{id}",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.HIDDEN__DATA_PRODUCT__READ, DataProductResolver
            )
        )
    ],
)
def get_data_product(id: UUID, db: DbSession) -> GetDataProductResponse:
    return DataProductService(db).get_data_product(id)


@router.get(
    "/{id}/input_ports",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.HIDDEN__DATA_PRODUCT__READ, DataProductResolver
            )
        )
    ],
)
def get_data_product_input_ports(
    id: UUID,
    db: DbSession,
) -> GetDataProductInputPortsResponse:
    return GetDataProductInputPortsResponse(
        input_ports=[
            AbstractDataProductInputPort.model_validate(input_port)
            for input_port in DataProductService(db).get_input_ports(id)
        ]
    )


@router.get(
    "/{id}/rolled_up_tags",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.HIDDEN__DATA_PRODUCT__READ, DataProductResolver
            )
        )
    ],
)
def get_data_product_rolled_up_tags(
    id: UUID, db: DbSession
) -> GetDataProductRolledUpTagsResponse:
    return GetDataProductRolledUpTagsResponse(
        rolled_up_tags=DataProductService(db).get_rolled_up_tags(id)
    )


@router.post(
    "/{id}/input_ports/{output_port_id}/cancel",
    responses=_input_ports_responses,
    dependencies=[
        Depends(
            Authorization.any_of(
                Authorization.enforce(
                    Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS,
                    DataProductResolver,
                ),
                PendingRequester(),
            )
        ),
    ],
)
def cancel_input_port_for_data_product(
    id: UUID,
    output_port_id: UUID,
    authenticated_user: AuthenticatedUser,
    db: DbSession,
) -> CancelInputPortForDataProductResponse:
    input_port = DataProductService(db).cancel_input_port_request(
        id, output_port_id, actor=authenticated_user
    )

    EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_DATASET_LINK_CANCELLED,
            subject_id=id,
            subject_type=EventEntityType.DATA_PRODUCT,
            target_id=input_port.output_port_id,
            target_type=EventEntityType.OUTPUT_PORT,
            actor_id=authenticated_user.id,
        ),
    )

    return CancelInputPortForDataProductResponse(input_port_link=input_port.id)


@router.delete(
    "/{id}/input_ports/{output_port_id}",
    responses=_input_ports_responses,
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS,
                DataProductResolver,
            )
        ),
    ],
)
def remove_input_port_for_data_product(
    id: UUID,
    output_port_id: UUID,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    input_port = DataProductService(db).remove_input_port(id, output_port_id)

    event_id = EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_DATASET_LINK_REMOVED,
            subject_id=id,
            subject_type=EventEntityType.DATA_PRODUCT,
            target_id=input_port.output_port_id,
            target_type=EventEntityType.OUTPUT_PORT,
            actor_id=authenticated_user.id,
        ),
    )
    if input_port.status == InputPortStatus.APPROVED:
        NotificationService(db).create_data_product_notifications(
            data_product_id=id, event_id=event_id
        )


@router.get(
    "/{id}/settings",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.HIDDEN__DATA_PRODUCT__READ, DataProductResolver
            )
        )
    ],
)
def get_data_product_settings(
    id: UUID, db: DbSession
) -> GetDataProductSettingsResponse:
    return GetDataProductSettingsResponse(
        data_product_settings=DataProductService(db).get_data_product_settings(id)
    )
