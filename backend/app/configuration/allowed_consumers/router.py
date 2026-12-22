from typing import Annotated

from fastapi import APIRouter, Depends

from app.configuration.allowed_consumers.schema_request import (
    AllowedConsumersUpdate,
)
from app.configuration.allowed_consumers.schema_response import (
    TechnicalAssetTypeAllowedConsumers,
)
from app.configuration.allowed_consumers.service import (
    CONSUMERS_CUT_OFF_ERROR,
    TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR,
    AllowedConsumersService,
)
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import EmptyResolver
from app.core.errors.router_responses import process_errors_as_route_responses

router = APIRouter(
    tags=["Configuration - Allowed Consumers"],
    prefix="/v2/configuration/allowed_consumers",
)


@router.put(
    "/{technical_asset_type}",
    responses=process_errors_as_route_responses(
        [TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR, CONSUMERS_CUT_OFF_ERROR]
    ),
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__UPDATE_CONFIGURATION, EmptyResolver)
        ),
    ],
)
def update_allowed_consumers(
    technical_asset_type: str,
    update: AllowedConsumersUpdate,
    service: Annotated[AllowedConsumersService, Depends(AllowedConsumersService)],
) -> TechnicalAssetTypeAllowedConsumers:
    return TechnicalAssetTypeAllowedConsumers(
        technical_asset_type=technical_asset_type,
        allowed_consumers=service.update_allowed_consumers(
            technical_asset_type, update.allowed_consumers
        ),
    )
