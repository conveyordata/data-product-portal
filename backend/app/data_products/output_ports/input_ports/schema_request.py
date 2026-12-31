from typing import Optional, Self
from uuid import UUID

from pydantic import model_validator

from app.shared.schema import ORMModel


def _exactly_one_consumer(data_product_id: Optional[UUID], identity_id: Optional[UUID]):
    if (data_product_id is None) == (identity_id is None):
        raise ValueError("Give exactly one consumer: a Data Product or an identity")


class ApproveOutputPortAsInputPortRequest(ORMModel):
    consuming_data_product_id: Optional[UUID] = None
    consuming_identity_id: Optional[UUID] = None
    decision_note: Optional[str] = None

    @model_validator(mode="after")
    def _one_consumer(self) -> Self:
        _exactly_one_consumer(
            self.consuming_data_product_id, self.consuming_identity_id
        )
        return self


class DenyOutputPortAsInputPortRequest(ORMModel):
    consuming_data_product_id: Optional[UUID] = None
    consuming_identity_id: Optional[UUID] = None
    decision_note: str

    @model_validator(mode="after")
    def _one_consumer(self) -> Self:
        _exactly_one_consumer(
            self.consuming_data_product_id, self.consuming_identity_id
        )
        return self


class RenewOutputPortAsInputPortRequest(ORMModel):
    consuming_data_product_id: Optional[UUID] = None
    consuming_identity_id: Optional[UUID] = None

    @model_validator(mode="after")
    def _one_consumer(self) -> Self:
        _exactly_one_consumer(
            self.consuming_data_product_id, self.consuming_identity_id
        )
        return self


class RevokeOutputPortAsInputPortRequest(ORMModel):
    consuming_data_product_id: Optional[UUID] = None
    consuming_identity_id: Optional[UUID] = None

    @model_validator(mode="after")
    def _one_consumer(self) -> Self:
        _exactly_one_consumer(
            self.consuming_data_product_id, self.consuming_identity_id
        )
        return self


class RemoveOutputPortAsInputPortRequest(ORMModel):
    consuming_data_product_id: UUID


class GrantOutputPortAccessRequest(ORMModel):
    consuming_abstract_data_product_id: Optional[UUID] = None
    consuming_identity_id: Optional[UUID] = None
    justification: str
    access_mode_id: Optional[UUID] = None

    @model_validator(mode="after")
    def _one_consumer(self) -> Self:
        _exactly_one_consumer(
            self.consuming_abstract_data_product_id, self.consuming_identity_id
        )
        return self
