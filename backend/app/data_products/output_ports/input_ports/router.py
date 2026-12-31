from typing import Iterable
from uuid import UUID

from fastapi import APIRouter, Depends

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.abstract_data_product.service import AbstractDataProductService
from app.configuration.allowed_consumers.service import (
    OUTPUT_PORT_NOT_ALLOWED_FOR_DATA_PRODUCTS_ERROR,
    OUTPUT_PORT_NOT_ALLOWED_FOR_IDENTITIES_ERROR,
)
from app.core.auth.auth import AuthenticatedUser
from app.core.authz import (
    Action,
    Authorization,
    OutputPortResolver,
)
from app.core.errors.router_responses import process_errors_as_route_responses
from app.data_products.output_ports.input_ports.schema_request import (
    ApproveOutputPortAsInputPortRequest,
    DenyOutputPortAsInputPortRequest,
    GrantOutputPortAccessRequest,
    RemoveOutputPortAsInputPortRequest,
    RenewOutputPortAsInputPortRequest,
    RevokeOutputPortAsInputPortRequest,
)
from app.data_products.output_ports.input_ports.schema_response import (
    GetInputPortsForOutputPortResponse,
)
from app.data_products.output_ports.input_ports.service import InputPortService
from app.database.deps import DbSession
from app.events.enums import EventEntityType, EventType
from app.events.schema import CreateEvent
from app.events.service import EventService
from app.identities.service import IdentityService
from app.users.notifications.service import NotificationService

router = APIRouter(
    tags=["Data Products - Output ports - Input ports"],
    prefix="/v2/data_products/{data_product_id}/output_ports/{output_port_id}/input_ports",
)


@router.post(
    "/grant",
    responses=process_errors_as_route_responses(
        [
            OUTPUT_PORT_NOT_ALLOWED_FOR_DATA_PRODUCTS_ERROR,
            OUTPUT_PORT_NOT_ALLOWED_FOR_IDENTITIES_ERROR,
        ]
    ),
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST,
                OutputPortResolver,
                object_id="output_port_id",
            )
        ),
    ],
)
def grant_output_port_access(
    data_product_id: UUID,
    output_port_id: UUID,
    body: GrantOutputPortAccessRequest,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    match body:
        case GrantOutputPortAccessRequest(consuming_identity_id=UUID() as identity_id):
            IdentityService(db).grant_output_port_access(
                identity_id=identity_id,
                data_product_id=data_product_id,
                output_port_id=output_port_id,
                justification=body.justification,
                access_mode_id=body.access_mode_id,
                actor=authenticated_user,
            )
            _record_identity_event(
                db,
                EventType.DATA_PRODUCT_DATASET_LINK_APPROVED,
                output_port_id,
                identity_id,
                authenticated_user.id,
                NotificationService(db).get_identity_user_ids([identity_id]),
            )
        case GrantOutputPortAccessRequest(
            consuming_abstract_data_product_id=UUID() as consumer_id
        ):
            input_port = AbstractDataProductService(db).grant_output_port_access(
                consumer_id=consumer_id,
                data_product_id=data_product_id,
                output_port_id=output_port_id,
                justification=body.justification,
                access_mode_id=body.access_mode_id,
                actor=authenticated_user,
            )

            event_id = EventService(db).create_event(
                CreateEvent(
                    name=EventType.DATA_PRODUCT_DATASET_LINK_APPROVED,
                    subject_id=output_port_id,
                    subject_type=EventEntityType.OUTPUT_PORT,
                    target_id=input_port.consuming_abstract_data_product_id,
                    target_type=EventEntityType.for_consumer(
                        input_port.consuming_abstract_data_product_type
                    ),
                    actor_id=authenticated_user.id,
                ),
            )
            notification_service = NotificationService(db)
            notification_service.create_output_port_notifications(
                output_port_id=output_port_id, event_id=event_id
            )
            notification_service.create_consumer_notifications(
                consumer_id=input_port.consuming_abstract_data_product_id,
                event_id=event_id,
            )


def _record_identity_event(
    db: DbSession,
    name: EventType,
    output_port_id: UUID,
    identity_id: UUID,
    actor_id: UUID,
    receiver_ids: Iterable[UUID],
) -> None:
    event_id = EventService(db).create_event(
        CreateEvent(
            name=name,
            subject_id=output_port_id,
            subject_type=EventEntityType.OUTPUT_PORT,
            target_id=identity_id,
            target_type=EventEntityType.IDENTITY,
            actor_id=actor_id,
        ),
    )
    NotificationService(db).create_output_port_notifications(
        output_port_id=output_port_id,
        event_id=event_id,
        extra_receiver_ids=receiver_ids,
    )


@router.get(
    "/",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.HIDDEN__OUTPUT_PORT__READ,
                OutputPortResolver,
                object_id="output_port_id",
            )
        )
    ],
)
def get_input_ports_for_output_port(
    data_product_id: UUID,
    output_port_id: UUID,
    db: DbSession,
) -> GetInputPortsForOutputPortResponse:
    return GetInputPortsForOutputPortResponse(
        input_ports=InputPortService(db).get_consuming_data_products(
            output_port_id,
            data_product_id,
        )
    )


@router.post(
    "/approve",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST,
                OutputPortResolver,
                object_id="output_port_id",
            )
        ),
    ],
)
def approve_output_port_as_input_port(
    data_product_id: UUID,
    output_port_id: UUID,
    body: ApproveOutputPortAsInputPortRequest,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    match body:
        case ApproveOutputPortAsInputPortRequest(
            consuming_identity_id=UUID() as identity_id
        ):
            requested_by_id = InputPortService(db).approve_identity_request(
                data_product_id=data_product_id,
                output_port_id=output_port_id,
                consuming_identity_id=identity_id,
                actor=authenticated_user,
                decision_note=body.decision_note,
            )
            _record_identity_event(
                db,
                EventType.DATA_PRODUCT_DATASET_LINK_APPROVED,
                output_port_id,
                identity_id,
                authenticated_user.id,
                [
                    requested_by_id,
                    *NotificationService(db).get_identity_user_ids([identity_id]),
                ],
            )
        case ApproveOutputPortAsInputPortRequest(
            consuming_data_product_id=UUID() as consumer_id
        ):
            approved_input_port = InputPortService(
                db
            ).approve_output_port_as_input_port(
                data_product_id=data_product_id,
                output_port_id=output_port_id,
                consuming_data_product_id=consumer_id,
                actor=authenticated_user,
                decision_note=body.decision_note,
            )

            event_id = EventService(db).create_event(
                CreateEvent(
                    name=EventType.DATA_PRODUCT_DATASET_LINK_APPROVED,
                    subject_id=approved_input_port.output_port_id,
                    subject_type=EventEntityType.OUTPUT_PORT,
                    target_id=approved_input_port.consuming_abstract_data_product_id,
                    target_type=EventEntityType.for_consumer(
                        approved_input_port.consuming_abstract_data_product_type
                    ),
                    actor_id=authenticated_user.id,
                ),
            )
            NotificationService(db).create_output_port_notifications(
                output_port_id=approved_input_port.output_port_id,
                event_id=event_id,
                extra_receiver_ids=[approved_input_port.requested_by_id],
            )


@router.post(
    "/deny",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST,
                OutputPortResolver,
                object_id="output_port_id",
            )
        ),
    ],
)
def deny_output_port_as_input_port(
    data_product_id: UUID,
    output_port_id: UUID,
    body: DenyOutputPortAsInputPortRequest,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    match body:
        case DenyOutputPortAsInputPortRequest(
            consuming_identity_id=UUID() as identity_id
        ):
            requested_by_id = InputPortService(db).deny_identity_request(
                data_product_id=data_product_id,
                output_port_id=output_port_id,
                consuming_identity_id=identity_id,
                actor=authenticated_user,
                decision_note=body.decision_note,
            )
            _record_identity_event(
                db,
                EventType.DATA_PRODUCT_DATASET_LINK_DENIED,
                output_port_id,
                identity_id,
                authenticated_user.id,
                [requested_by_id, identity_id],
            )
        case DenyOutputPortAsInputPortRequest(
            consuming_data_product_id=UUID() as consumer_id
        ):
            input_port = InputPortService(db).deny_output_port_as_input_port(
                data_product_id=data_product_id,
                output_port_id=output_port_id,
                consuming_data_product_id=consumer_id,
                actor=authenticated_user,
                decision_note=body.decision_note,
            )

            event_id = EventService(db).create_event(
                CreateEvent(
                    name=EventType.DATA_PRODUCT_DATASET_LINK_DENIED,
                    subject_id=input_port.output_port_id,
                    subject_type=EventEntityType.OUTPUT_PORT,
                    target_id=input_port.consuming_abstract_data_product_id,
                    target_type=EventEntityType.for_consumer(
                        input_port.consuming_abstract_data_product_type
                    ),
                    actor_id=authenticated_user.id,
                ),
            )
            NotificationService(db).create_output_port_notifications(
                output_port_id=input_port.output_port_id,
                event_id=event_id,
                extra_receiver_ids=[input_port.requested_by_id],
            )


@router.post(
    "/renew",
    responses=process_errors_as_route_responses(
        [
            OUTPUT_PORT_NOT_ALLOWED_FOR_DATA_PRODUCTS_ERROR,
            OUTPUT_PORT_NOT_ALLOWED_FOR_IDENTITIES_ERROR,
        ]
    ),
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST,
                OutputPortResolver,
                object_id="output_port_id",
            )
        ),
    ],
)
def renew_output_port_as_input_port(
    data_product_id: UUID,
    output_port_id: UUID,
    body: RenewOutputPortAsInputPortRequest,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    match body:
        case RenewOutputPortAsInputPortRequest(
            consuming_identity_id=UUID() as identity_id
        ):
            requested_by_id = IdentityService(db).renew_output_port_access(
                identity_id=identity_id,
                data_product_id=data_product_id,
                output_port_id=output_port_id,
                actor=authenticated_user,
            )
            _record_identity_event(
                db,
                EventType.DATA_PRODUCT_DATASET_LINK_APPROVED,
                output_port_id,
                identity_id,
                authenticated_user.id,
                [
                    requested_by_id,
                    *NotificationService(db).get_identity_user_ids([identity_id]),
                ],
            )
        case RenewOutputPortAsInputPortRequest(
            consuming_data_product_id=UUID() as consumer_id
        ):
            input_port = AbstractDataProductService(db).renew_output_port_as_input_port(
                data_product_id=data_product_id,
                output_port_id=output_port_id,
                consuming_data_product_id=consumer_id,
                actor=authenticated_user,
            )

            event_id = EventService(db).create_event(
                CreateEvent(
                    name=EventType.DATA_PRODUCT_DATASET_LINK_APPROVED,
                    subject_id=input_port.output_port_id,
                    subject_type=EventEntityType.OUTPUT_PORT,
                    target_id=input_port.consuming_abstract_data_product_id,
                    target_type=EventEntityType.DATA_PRODUCT,
                    actor_id=authenticated_user.id,
                ),
            )
            NotificationService(db).create_output_port_notifications(
                output_port_id=input_port.output_port_id,
                event_id=event_id,
                extra_receiver_ids=[input_port.requested_by_id],
            )


@router.post(
    "/revoke",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.OUTPUT_PORT__REVOKE_DATAPRODUCT_ACCESS,
                OutputPortResolver,
                object_id="output_port_id",
            )
        ),
    ],
)
def revoke_output_port_as_input_port(
    data_product_id: UUID,
    output_port_id: UUID,
    body: RevokeOutputPortAsInputPortRequest,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    match body:
        case RevokeOutputPortAsInputPortRequest(
            consuming_identity_id=UUID() as identity_id
        ):
            InputPortService(db).revoke_identity_access(
                data_product_id=data_product_id,
                output_port_id=output_port_id,
                consuming_identity_id=identity_id,
                actor=authenticated_user,
            )
            _record_identity_event(
                db,
                EventType.DATA_PRODUCT_DATASET_LINK_REVOKED,
                output_port_id,
                identity_id,
                authenticated_user.id,
                NotificationService(db).get_identity_user_ids([identity_id]),
            )
        case RevokeOutputPortAsInputPortRequest(
            consuming_data_product_id=UUID() as consumer_id
        ):
            input_port = InputPortService(db).revoke_output_port_as_input_port(
                data_product_id=data_product_id,
                output_port_id=output_port_id,
                consuming_data_product_id=consumer_id,
                actor=authenticated_user,
            )

            event_id = EventService(db).create_event(
                CreateEvent(
                    name=EventType.DATA_PRODUCT_DATASET_LINK_REVOKED,
                    subject_id=input_port.output_port_id,
                    subject_type=EventEntityType.OUTPUT_PORT,
                    target_id=input_port.consuming_abstract_data_product_id,
                    target_type=EventEntityType.for_consumer(
                        input_port.consuming_abstract_data_product_type
                    ),
                    actor_id=authenticated_user.id,
                ),
            )
            notification_service = NotificationService(db)
            notification_service.create_output_port_notifications(
                output_port_id=input_port.output_port_id,
                event_id=event_id,
                extra_receiver_ids=[input_port.requested_by_id],
            )
            notification_service.create_consumer_notifications(
                consumer_id=input_port.consuming_abstract_data_product_id,
                event_id=event_id,
            )


@router.post(
    "/remove",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.OUTPUT_PORT__REVOKE_DATAPRODUCT_ACCESS,
                OutputPortResolver,
                object_id="output_port_id",
            )
        ),
    ],
)
def remove_output_port_as_input_port(
    data_product_id: UUID,
    output_port_id: UUID,
    body: RemoveOutputPortAsInputPortRequest,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    input_port = InputPortService(db).remove_output_port_as_input_port(
        data_product_id=data_product_id,
        output_port_id=output_port_id,
        consuming_data_product_id=body.consuming_data_product_id,
    )
    event_id = EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_PRODUCT_DATASET_LINK_REMOVED,
            subject_id=input_port.output_port_id,
            subject_type=EventEntityType.OUTPUT_PORT,
            target_id=input_port.consuming_abstract_data_product_id,
            target_type=EventEntityType.for_consumer(
                input_port.consuming_abstract_data_product_type
            ),
            actor_id=authenticated_user.id,
        ),
    )
    if input_port.status == InputPortStatus.APPROVED:
        notification_service = NotificationService(db)
        notification_service.create_output_port_notifications(
            output_port_id=input_port.output_port_id,
            event_id=event_id,
            extra_receiver_ids=[input_port.requested_by_id],
        )
        notification_service.create_consumer_notifications(
            consumer_id=input_port.consuming_abstract_data_product_id,
            event_id=event_id,
        )
