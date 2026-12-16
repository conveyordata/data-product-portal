import factory

from app.configuration.technical_asset_sharing.enums import TechnicalAssetSharing
from app.configuration.technical_asset_sharing.model import TechnicalAssetTypeSharing


class TechnicalAssetTypeSharingFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = TechnicalAssetTypeSharing

    technical_asset_type = "FakeTechnicalAssetConfiguration"
    shareable_with = TechnicalAssetSharing.NONE
