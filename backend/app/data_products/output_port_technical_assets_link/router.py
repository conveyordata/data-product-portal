from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.auth.auth import AuthenticatedUser
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import DataProductResolver
from app.core.errors.router_responses import process_errors_as_route_responses
from app.data_products.output_port_technical_assets_link.schema_request import (
    LinkTechnicalAssetToOutputPortRequest,
    UnLinkTechnicalAssetToOutputPortRequest,
)
from app.data_products.output_port_technical_assets_link.schema_response import (
    LinkTechnicalAssetsToOutputPortResponse,
)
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
from app.users.notifications.service import NotificationService

router = APIRouter(
    tags=["Data Products - Technical assets"],
    prefix="/v2/data_products/{data_product_id}/output_ports/{output_port_id}/technical_assets",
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
        **process_errors_as_route_responses(
            [
                TECHNICAL_ASSET_NOT_ACTIVE_ERROR,
                TECHNICAL_ASSET_ALREADY_LINKED_ERROR,
                TECHNICAL_ASSET_ACCESS_MODES_INCOMPATIBLE_ERROR,
                TECHNICAL_ASSET_NOT_SHAREABLE_ERROR,
            ]
        ),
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
    db: DbSession,
    authenticated_user: AuthenticatedUser,
) -> LinkTechnicalAssetsToOutputPortResponse:
    output_port_link = TechnicalAssetService(db).link_output_port_to_technical_asset(
        data_product_id, link_request.technical_asset_id, output_port_id
    )

    event_id = EventService(db).create_event(
        CreateEvent(
            name=EventType.DATA_OUTPUT_DATASET_LINK_ADDED,
            subject_id=link_request.technical_asset_id,
            subject_type=EventEntityType.TECHNICAL_ASSET,
            target_id=output_port_id,
            target_type=EventEntityType.OUTPUT_PORT,
            actor_id=authenticated_user.id,
        ),
    )
    NotificationService(db).create_data_product_notifications(
        data_product_id=data_product_id, event_id=event_id
    )
    return LinkTechnicalAssetsToOutputPortResponse(link_id=output_port_link.id)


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
