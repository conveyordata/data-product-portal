from uuid import UUID

from app.shared.schema import ORMModel


class LinkTechnicalAssetToOutputPortRequest(ORMModel):
    technical_asset_id: UUID


class UnLinkTechnicalAssetToOutputPortRequest(ORMModel):
    technical_asset_id: UUID
