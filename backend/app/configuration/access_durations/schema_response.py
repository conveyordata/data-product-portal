from uuid import UUID

from app.configuration.access_durations.enums import (
    AccessDurationConsumerType,
    AccessDurationType,
)
from app.shared.schema import ORMModel


class AccessDuration(ORMModel):
    id: UUID
    consumer_type: AccessDurationConsumerType
    access_duration_type: AccessDurationType
    days: int | None
    is_default: bool


class TimeBoundAccessEnabledResponse(ORMModel):
    enabled: bool


class ExpiringSoonThresholdResponse(ORMModel):
    days: int


class GetAccessDurationResponse(ORMModel):
    access_durations: list[AccessDuration]


class UpdateAccessDurationResponse(ORMModel):
    access_durations: list[AccessDuration]
