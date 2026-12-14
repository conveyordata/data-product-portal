from copy import deepcopy
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app.authorization.role_assignments.output_port.service import RoleAssignmentService
from app.core.auth.auth import AuthenticatedUser
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import (
    DataProductResolver,
    OutputPortResolver,
)
from app.core.errors.router_responses import process_errors_as_route_responses
from app.data_products.output_port_technical_assets_link.schema_request import (
    ApproveLinkBetweenTechnicalAssetAndOutputPortRequest,
    DenyLinkBetweenTechnicalAssetAndOutputPortRequest,
    LinkTechnicalAssetToOutputPortRequest,
    UnLinkTechnicalAssetToOutputPortRequest,
)
from app.data_products.output_port_technical_assets_link.schema_response import (
    LinkTechnicalAssetsToOutputPortResponse,
)
from app.data_products.output_port_technical_assets_link.service import (
    TechnicalAssetOutputPortService,
)
from app.data_products.technical_assets import email
from app.data_products.technical_assets.service import (
    TECHNICAL_ASSET_ACCESS_MODES_INCOMPATIBLE_ERROR,
    TECHNICAL_ASSET_ALREADY_LINKED_ERROR,
    TECHNICAL_ASSET_NOT_ACTIVE_ERROR,
    TECHNICAL_ASSET_NOT_SHAREABLE_ERROR,
    TechnicalAssetService,
)
from app.database.deps import DbSession
from app.events.enums import EventEntityType, EventType
from app.events.schema import CreateEvent
from app.events.service import EventService
from app.users.model import User as UserModel
from app.users.notifications.service import NotificationService

router = APIRouter(
    tags=["Data Products - Technical assets"],
    prefix="/v2/data_products/{data_product_id}/output_ports/{output_port_id}/technical_assets",
)


@router.post(
    "/approve_link_request",
    responses=process_errors_as_route_responses(
        [
            TECHNICAL_ASSET_NOT_ACTIVE_ERROR,
            TECHNICAL_ASSET_ALREADY_LINKED_ERROR,
            TECHNICAL_ASSET_ACCESS_MODES_INCOMPATIBLE_ERROR,
            TECHNICAL_ASSET_NOT_SHAREABLE_ERROR,
        ]
    ),
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST,
                OutputPortResolver,
                object_id="output_port_id",
            )
        ),
    ],
)
def approve_output_port_technical_asset_link(
    data_product_id: UUID,
    output_port_id: UUID,
    link_request: ApproveLinkBetweenTechnicalAssetAndOutputPortRequest,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    _approve_link(
        db,
        data_product_id=data_product_id,
        technical_asset_id=link_request.technical_asset_id,
        output_port_id=output_port_id,
        actor=authenticated_user,
    )


def _approve_link(
    db: Session,
    *,
    data_product_id: UUID,
    technical_asset_id: UUID,
    output_port_id: UUID,
    actor: UserModel,
) -> None:
    output_link = TechnicalAssetOutputPortService(db).approve_technical_asset_link(
        data_product_id=data_product_id,
        technical_asset_id=technical_asset_id,
        output_port_id=output_port_id,
        actor=actor,
    )
    event_id = EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_OUTPUT_DATASET_LINK_APPROVED,
            subject_id=output_link.output_port_id,
            subject_type=EventEntityType.OUTPUT_PORT,
            target_id=output_link.technical_asset_id,
            target_type=EventEntityType.TECHNICAL_ASSET,
            actor_id=actor.id,
        ),
    )
    NotificationService(db).create_dataset_notifications(
        dataset_id=output_link.output_port_id,
        event_id=event_id,
        extra_receiver_ids=[output_link.requested_by_id],
    )


@router.post(
    "/deny_link_request",
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST,
                OutputPortResolver,
                object_id="output_port_id",
            )
        ),
    ],
)
def deny_output_port_technical_asset_link(
    data_product_id: UUID,
    output_port_id: UUID,
    link_request: DenyLinkBetweenTechnicalAssetAndOutputPortRequest,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    output_link = TechnicalAssetOutputPortService(db).deny_technical_asset_link(
        data_product_id=data_product_id,
        technical_asset_id=link_request.technical_asset_id,
        output_port_id=output_port_id,
        actor=authenticated_user,
    )

    event_id = EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_OUTPUT_DATASET_LINK_DENIED,
            subject_id=output_link.output_port_id,
            subject_type=EventEntityType.OUTPUT_PORT,
            target_id=output_link.technical_asset_id,
            target_type=EventEntityType.TECHNICAL_ASSET,
            actor_id=authenticated_user.id,
        ),
    )
    NotificationService(db).create_dataset_notifications(
        dataset_id=output_link.output_port_id,
        event_id=event_id,
        extra_receiver_ids=[output_link.requested_by_id],
    )


@router.post(
    "/add",
    responses={
        404: {
            "description": "Data Product not found",
            "content": {
                "application/json": {"example": {"detail": "Data Product id not found"}}
            },
        },
        **process_errors_as_route_responses([TECHNICAL_ASSET_NOT_SHAREABLE_ERROR]),
    },
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DATA_PRODUCT__REQUEST_TECHNICAL_ASSET_LINK,
                DataProductResolver,
                object_id="data_product_id",
            )
        ),
    ],
)
def link_output_port_to_technical_asset(
    data_product_id: UUID,
    output_port_id: UUID,
    link_request: LinkTechnicalAssetToOutputPortRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> LinkTechnicalAssetsToOutputPortResponse:
    output_port_link = TechnicalAssetService(db).link_output_port_to_technical_asset(
        data_product_id,
        link_request.technical_asset_id,
        output_port_id,
        actor=authenticated_user,
    )

    EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_OUTPUT_DATASET_LINK_REQUESTED,
            subject_id=link_request.technical_asset_id,
            subject_type=EventEntityType.TECHNICAL_ASSET,
            target_id=output_port_id,
            target_type=EventEntityType.OUTPUT_PORT,
            actor_id=authenticated_user.id,
        ),
    )

    context = OutputPortResolver.context(db, output_port_id)
    if Authorization(db).has_access(
        sub=str(authenticated_user.id),
        dom=context.domain_id,
        obj=context.object_id,
        parent=context.parent_id,
        act=Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST,
    ):
        _approve_link(
            db,
            data_product_id=data_product_id,
            technical_asset_id=link_request.technical_asset_id,
            output_port_id=output_port_id,
            actor=authenticated_user,
        )
    else:
        approvers = RoleAssignmentService(db).users_with_authz_action(
            output_port_id,
            Action.OUTPUT_PORT__APPROVE_TECHNICAL_ASSET_LINK_REQUEST,
        )
        if approvers:
            background_tasks.add_task(
                email.send_link_output_port_email(
                    output_port_link.output_port,
                    output_port_link.technical_asset,
                    requester=deepcopy(authenticated_user),
                    approvers=[deepcopy(approver) for approver in approvers],
                )
            )
    return LinkTechnicalAssetsToOutputPortResponse(
        link_id=output_port_link.id, status=output_port_link.status
    )


@router.delete(
    "/remove",
    responses={
        404: {
            "description": "Data Product not found",
            "content": {
                "application/json": {"example": {"detail": "Data Product id not found"}}
            },
        },
    },
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS,
                DataProductResolver,
                object_id="data_product_id",
            )
        ),
    ],
)
def unlink_output_port_from_technical_asset(
    data_product_id: UUID,
    output_port_id: UUID,
    link_request: UnLinkTechnicalAssetToOutputPortRequest,
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> None:
    technical_asset = TechnicalAssetService(db).unlink_output_port_from_technical_asset(
        data_product_id=data_product_id,
        id=link_request.technical_asset_id,
        output_port_id=output_port_id,
    )

    event_id = EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_OUTPUT_DATASET_LINK_REMOVED,
            subject_id=link_request.technical_asset_id,
            subject_type=EventEntityType.TECHNICAL_ASSET,
            target_id=output_port_id,
            target_type=EventEntityType.OUTPUT_PORT,
            actor_id=authenticated_user.id,
        ),
    )
    NotificationService(db).create_data_product_notifications(
        data_product_id=technical_asset.owner_id, event_id=event_id
    )
