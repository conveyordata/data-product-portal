from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.shared.schema import ORMModel


class TechnicalAssetTypeAllowedConsumers(ORMModel):
    technical_asset_type: str
    allowed_consumers: AllowedConsumers
