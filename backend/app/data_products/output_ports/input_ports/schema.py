from datetime import date
from typing import Optional
from uuid import UUID

from app.abstract_data_product.input_ports.enums import (
    InputPortRequestDecision,
    InputPortStatus,
    RenewalStatus,
)
from app.configuration.access_durations.enums import AccessDurationType
from app.configuration.access_modes.schema_response import AccessMode
from app.shared.schema import ApiDateTime, ORMModel
from app.users.schema import User


class InputPortRequestBase(ORMModel):
    id: UUID
    justification: str
    decision_note: Optional[str] = None
    valid_from: Optional[date] = None
    valid_until: Optional[date]
    access_duration_type: AccessDurationType
    requested_duration_days: Optional[int] = None
    requested_by: User
    decided_by: Optional[User] = None
    decision: InputPortRequestDecision
    revoked_at: Optional[ApiDateTime] = None
    revoked_by: Optional[User] = None
    created_on: ApiDateTime
    requested_on: ApiDateTime
    access_mode: Optional[AccessMode] = None


class InputPortBase(ORMModel):
    id: UUID
    status: InputPortStatus
    current_request: InputPortRequestBase
    renewal_status: Optional[RenewalStatus] = None
