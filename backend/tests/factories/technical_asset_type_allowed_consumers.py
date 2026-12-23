import factory

from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.configuration.allowed_consumers.model import TechnicalAssetTypeAllowedConsumers


class TechnicalAssetTypeAllowedConsumersFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = TechnicalAssetTypeAllowedConsumers

    technical_asset_type = "FakeTechnicalAssetConfiguration"
    allowed_consumers = AllowedConsumers.NONE
