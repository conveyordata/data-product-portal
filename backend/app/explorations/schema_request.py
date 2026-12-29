from typing import Annotated, Optional
from uuid import UUID

from annotated_types import MinLen

from app.abstract_data_product.schema_request import (
    RequestInputPortsForAbstractDataProductRequestItem,
)
from app.shared.schema import ORMModel


class RequestInputPortsForExplorationRequest(ORMModel):
    output_ports: Annotated[
        list[RequestInputPortsForAbstractDataProductRequestItem], MinLen(1)
    ]
    justification: str


class CreateExplorationRequest(ORMModel):
    name: str
    namespace: str
    description: str
    domain_id: UUID


class CreateExplorationRequestWithInputPorts(CreateExplorationRequest):
    input_ports: Optional[RequestInputPortsForExplorationRequest] = None
