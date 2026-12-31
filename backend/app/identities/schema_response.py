from typing import Any, Sequence
from uuid import UUID

from app.data_products.output_ports.input_ports.schema import InputPortBase
from app.shared.schema import ORMModel


class IdentityBatchCreateError(ORMModel):
    item: Any
    errors: list[str]


class IdentityBatchCreateResponse(ORMModel):
    ids: list[UUID]
    errors: list[IdentityBatchCreateError]


class RequestInputPortsForIdentityResponse(ORMModel):
    input_port_ids: list[UUID]


class CancelInputPortForIdentityResponse(ORMModel):
    input_port_id: UUID


class IdentityInputPort(InputPortBase):
    output_port_id: UUID


class GetInputPortsForIdentityResponse(ORMModel):
    input_ports: Sequence[IdentityInputPort]
