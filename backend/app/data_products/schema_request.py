from typing import Annotated, Optional
from uuid import UUID
from warnings import deprecated

from annotated_types import MinLen
from pydantic import Field, field_validator

from app.abstract_data_product.schema_request import (
    RequestInputPortsForAbstractDataProductRequestItem,
)
from app.data_products.model import DataProductVisibility
from app.data_products.status import AbstractDataProductStatus
from app.shared.schema import NonEmptyStr, ORMModel


class DataProductUpdate(ORMModel):
    name: NonEmptyStr
    namespace: str
    description: str
    type_id: UUID
    about: Optional[str] = None
    tag_ids: list[UUID] = []
    lifecycle_id: UUID
    environment_ids: Annotated[list[UUID], MinLen(1)] | None = None
    domain_id: UUID | None = Field(
        default=None,
        deprecated=True,
        exclude=True,
        description="DEPRECATED: Use 'PUT /api/v2/data_products/{id}/domain' instead. "
        "Rejected when it differs from the current Domain.",
    )

    @field_validator("environment_ids")
    @classmethod
    def validate_environment_ids(cls, value: list[UUID] | None) -> list[UUID]:
        if value is None:
            raise ValueError("Select at least one environment for the Data Product")
        return value


class RequestInputPortsForDataProductRequest(ORMModel):
    output_ports: Annotated[
        list[RequestInputPortsForAbstractDataProductRequestItem], MinLen(1)
    ]
    justification: str


class DataProductCreate(DataProductUpdate):
    domain_id: UUID
    visibility: DataProductVisibility = DataProductVisibility.DISCOVERABLE
    owners: Annotated[list[UUID], MinLen(1)]

    input_ports: Optional[RequestInputPortsForDataProductRequest] = None


class DataProductDomainUpdate(ORMModel):
    domain_id: UUID


class DataProductAboutUpdate(ORMModel):
    about: str


class DataProductStatusUpdate(ORMModel):
    status: AbstractDataProductStatus

    @field_validator("status")
    @classmethod
    def status_not_deleting(
        cls, v: AbstractDataProductStatus
    ) -> AbstractDataProductStatus:
        if v == AbstractDataProductStatus.DELETING:
            raise ValueError("Cannot manually set status to 'deleting'")
        return v


class DataProductUsageUpdate(ORMModel):
    usage: str


@deprecated("Use LinkInputPortsToDataProduct")
class LinkDatasetsToDataProduct(ORMModel):
    dataset_ids: list[UUID]
    justification: str


class LinkInputPortsToDataProduct(ORMModel):
    input_ports: list[UUID]
    justification: str
