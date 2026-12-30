from typing import Optional, Sequence
from uuid import UUID

from app.abstract_data_product.input_ports.enums import InputPortConsumerType
from app.abstract_data_product.schema_response import AbstractDataProductInfo
from app.data_products.output_ports.input_ports.schema import InputPortBase
from app.identities.schema import IdentityGet
from app.shared.schema import ORMModel


class OutputPortInputPort(InputPortBase):
    consumer_type: InputPortConsumerType
    consuming_abstract_data_product_id: Optional[UUID] = None
    consuming_abstract_data_product: Optional[AbstractDataProductInfo] = None
    consuming_identity_id: Optional[UUID] = None
    consuming_identity: Optional[IdentityGet] = None


class GetInputPortsForOutputPortResponse(ORMModel):
    input_ports: Sequence[OutputPortInputPort]
