from typing import Literal, Optional, Sequence, Union
from uuid import UUID

from pydantic import EmailStr

from app.abstract_data_product.input_ports.enums import (
    InputPortConsumerType,
    RenewalStatus,
)
from app.abstract_data_product.schema_response import AbstractDataProductInfo
from app.authorization.role_assignments.data_product.schema import (
    DataProductRoleAssignmentResponse,
)
from app.authorization.role_assignments.global_.schema import (
    GlobalRoleAssignmentResponse,
)
from app.data_products.output_ports.input_ports.schema import InputPortRequestBase
from app.data_products.output_ports.schema import OutputPort
from app.identities.schema import IdentityGet
from app.shared.schema import ApiDateTime, ORMModel
from app.users.enums import RequestTypes


class BaseUserGet(ORMModel):
    id: UUID
    email: EmailStr
    external_id: str
    first_name: str
    last_name: str
    has_seen_tour: bool
    deactivated_at: Optional[ApiDateTime] = None


class UserGet(BaseUserGet):
    pass


class UsersGet(BaseUserGet):
    global_role: Optional[GlobalRoleAssignmentResponse]


class GetUsersResponse(ORMModel):
    users: Sequence[UsersGet]


class UserCreateResponse(ORMModel):
    id: UUID


class DataProductRoleAssignmentRequest(DataProductRoleAssignmentResponse):
    request_type: Literal[RequestTypes.DataProductRoleAssignment] = (
        RequestTypes.DataProductRoleAssignment
    )


class UserInputPort(ORMModel):
    id: UUID
    consumer_type: InputPortConsumerType
    consuming_abstract_data_product_id: Optional[UUID] = None
    consuming_abstract_data_product: Optional[AbstractDataProductInfo] = None
    consuming_identity_id: Optional[UUID] = None
    consuming_identity: Optional[IdentityGet] = None
    output_port_id: UUID
    output_port: OutputPort
    renewal_status: Optional[RenewalStatus] = None
    current_request: InputPortRequestBase


class InputPortRequest(InputPortRequestBase):
    request_type: Literal[RequestTypes.InputPort] = RequestTypes.InputPort
    input_port: UserInputPort


Request = Union[
    InputPortRequest,
    DataProductRoleAssignmentRequest,
]


class PendingActionResponse(ORMModel):
    pending_actions: Sequence[Request]


class MyRequestsResponse(ORMModel):
    my_requests: Sequence[Request]
