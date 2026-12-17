from app.configuration.technical_asset_sharing.enums import TechnicalAssetSharing
from app.shared.schema import ORMModel


class TechnicalAssetTypeSharing(ORMModel):
    technical_asset_type: str
    shareable_with: TechnicalAssetSharing
