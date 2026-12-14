from typing import Optional
from uuid import UUID

from app.authorization.role_assignments.enums import DecisionStatus
from app.data_products.output_ports.schema import OutputPort
from app.data_products.technical_assets.schema import (
    TechnicalAsset as TechnicalAssetBaseSchema,
)
from app.shared.schema import ApiDateTime, ORMModel
from app.users.schema import User


class TechnicalAssetOutputPortAssociationsGet(ORMModel):
    id: UUID
    output_port_id: UUID
    output_port: OutputPort
    technical_asset_id: UUID
    technical_asset: TechnicalAssetBaseSchema
    status: DecisionStatus
    requested_on: ApiDateTime
    denied_on: Optional[ApiDateTime]
    approved_on: Optional[ApiDateTime]

    requested_by: User
    denied_by: Optional[User]
    approved_by: Optional[User]


class LinkTechnicalAssetsToOutputPortResponse(ORMModel):
    link_id: UUID
    status: DecisionStatus
