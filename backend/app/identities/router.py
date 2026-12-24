from fastapi import APIRouter, BackgroundTasks

from app.abstract_data_product.service import (
    ONLY_FOR_YOURSELF_ERROR,
    AbstractDataProductService,
)
from app.configuration.allowed_consumers.service import (
    OUTPUT_PORT_NOT_ALLOWED_FOR_IDENTITIES_ERROR,
)
from app.core.auth.auth import AuthenticatedUser
from app.core.errors.router_responses import process_errors_as_route_responses
from app.database.deps import DbSession
from app.events.enums import EventEntityType, EventType
from app.events.schema import CreateEvent
from app.events.service import EventService
from app.identities.schema_request import RequestInputPortsForIdentitiesRequest
from app.identities.schema_response import RequestInputPortsForIdentitiesResponse

router = APIRouter(tags=["Identities"], prefix="/v2/identities")


@router.post(
    "/input_ports",
    responses=process_errors_as_route_responses(
        [ONLY_FOR_YOURSELF_ERROR, OUTPUT_PORT_NOT_ALLOWED_FOR_IDENTITIES_ERROR]
    ),
)
def request_input_ports_for_identities(
    body: RequestInputPortsForIdentitiesRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> RequestInputPortsForIdentitiesResponse:
    service = AbstractDataProductService(db)
    input_ports = service.request_input_ports_for_identities(
        body.consuming_identity_ids,
        body.output_ports,
        body.justification,
        actor=authenticated_user,
    )
    EventService(db).create_events(
        [
            CreateEvent(
                name=EventType.DATA_PRODUCT_DATASET_LINK_REQUESTED
                if input_port.pending_request
                else EventType.DATA_PRODUCT_DATASET_LINK_APPROVED,
                subject_id=input_port.output_port_id,
                subject_type=EventEntityType.OUTPUT_PORT,
                target_id=input_port.consuming_identity_id,
                target_type=EventEntityType.IDENTITY,
                actor_id=authenticated_user.id,
            )
            for input_port in input_ports
        ]
    )
    service.send_input_port_requested_emails_to_output_port_owners(
        input_ports, background_tasks, authenticated_user
    )
    return RequestInputPortsForIdentitiesResponse(
        input_port_ids=[input_port.id for input_port in input_ports]
    )
