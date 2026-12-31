from typing import Annotated, Optional
from uuid import UUID

from annotated_types import MinLen

from app.configuration.access_durations.enums import AccessDurationType
from app.data_products.output_ports.status import OutputPortStatus
from app.shared.schema import NonEmptyStr, ORMModel


class OutputPortUpdate(ORMModel):
    name: NonEmptyStr
    namespace: str
    description: str
    access_type_id: UUID
    data_product_access_duration_type: AccessDurationType
    exploration_access_duration_type: AccessDurationType
    identity_access_duration_type: AccessDurationType
    about: Optional[str] = None
    lifecycle_id: Optional[UUID] = None
    tag_ids: list[UUID]


class CreateOutputPortRequest(OutputPortUpdate):
    owners: Annotated[list[UUID], MinLen(1)]


class OutputPortAboutUpdate(ORMModel):
    about: str


class OutputPortStatusUpdate(ORMModel):
    status: OutputPortStatus


class OutputPortUsageUpdate(ORMModel):
    usage: str
