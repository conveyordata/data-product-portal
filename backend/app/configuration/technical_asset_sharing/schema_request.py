from app.configuration.technical_asset_sharing.enums import TechnicalAssetSharing
from app.shared.schema import ORMModel


class TechnicalAssetSharingUpdate(ORMModel):
    shareable_with: TechnicalAssetSharing
