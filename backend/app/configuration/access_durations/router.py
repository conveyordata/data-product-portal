from fastapi import APIRouter, Depends

from app.configuration.access_durations.enums import AccessDurationConsumerType
from app.configuration.access_durations.schema_request import AccessDurationUpdate
from app.configuration.access_durations.schema_response import (
    AccessDuration,
    ExpiringSoonThresholdResponse,
    GetAccessDurationResponse,
    TimeBoundAccessEnabledResponse,
    UpdateAccessDurationResponse,
)
from app.configuration.access_durations.service import AccessDurationService
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import EmptyResolver
from app.database.deps import DbSession
from app.settings import settings

router = APIRouter(
    tags=["Configuration - Access Durations"],
    prefix="/v2/configuration/access_durations",
)


@router.get("/enabled", response_model=TimeBoundAccessEnabledResponse)
def is_time_bound_access_enabled():
    return TimeBoundAccessEnabledResponse(enabled=settings.TIME_BOUND_ACCESS_ENABLED)


@router.get("/expiring_soon_threshold", response_model=ExpiringSoonThresholdResponse)
def get_expiring_soon_threshold():
    return ExpiringSoonThresholdResponse(days=settings.EXPIRING_SOON_THRESHOLD_DAYS)


@router.get("/{consumer_type}/default", response_model=AccessDuration)
def get_default_access_duration(
    consumer_type: AccessDurationConsumerType,
    db: DbSession,
):
    return AccessDurationService(db).get_default_access_duration(consumer_type)


@router.get("")
def get_all_access_durations(
    db: DbSession,
) -> GetAccessDurationResponse:
    return GetAccessDurationResponse(
        access_durations=AccessDurationService(db).get_access_durations()
    )


@router.put(
    "/{consumer_type}",
    dependencies=[
        Depends(
            Authorization.enforce(Action.GLOBAL__UPDATE_CONFIGURATION, EmptyResolver)
        ),
    ],
)
def update_access_duration(
    consumer_type: AccessDurationConsumerType,
    update: AccessDurationUpdate,
    db: DbSession,
) -> UpdateAccessDurationResponse:
    return UpdateAccessDurationResponse(
        access_durations=AccessDurationService(db).upsert_access_duration(
            consumer_type, update
        )
    )
