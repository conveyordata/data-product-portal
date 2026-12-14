from typing import Annotated

from fastapi import APIRouter, Depends

from app.configuration.technical_asset_sharing.schema_request import (
    TechnicalAssetSharingUpdate,
)
from app.configuration.technical_asset_sharing.schema_response import (
    IdentityConsumptionEnabledResponse,
    TechnicalAssetTypeSharing,
)
from app.configuration.technical_asset_sharing.service import (
    IDENTITY_CONSUMPTION_DISABLED_ERROR,
    TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR,
    TechnicalAssetSharingService,
)
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import EmptyResolver
from app.core.errors.router_responses import process_errors_as_route_responses
from app.settings import settings

router = APIRouter(
    tags=["Configuration - Technical Asset Sharing"],
    prefix="/v2/configuration/technical_asset_sharing",
)


@router.get("/identity_consumption_enabled")
def is_identity_consumption_enabled() -> IdentityConsumptionEnabledResponse:
    return IdentityConsumptionEnabledResponse(
        enabled=settings.IDENTITY_CONSUMPTION_ENABLED
    )


@router.put(
    "/{technical_asset_type}",
    responses=process_errors_as_route_responses(
        [TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR, IDENTITY_CONSUMPTION_DISABLED_ERROR]
    ),
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__UPDATE_CONFIGURATION, EmptyResolver)
        ),
    ],
)
def update_technical_asset_sharing(
    technical_asset_type: str,
    update: TechnicalAssetSharingUpdate,
    service: Annotated[
        TechnicalAssetSharingService, Depends(TechnicalAssetSharingService)
    ],
) -> TechnicalAssetTypeSharing:
    return TechnicalAssetTypeSharing(
        technical_asset_type=technical_asset_type,
        sharing=service.update_sharing(technical_asset_type, update.sharing),
    )
