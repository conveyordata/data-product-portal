from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.shared.schema import ORMModel


class AllowedConsumersUpdate(ORMModel):
    allowed_consumers: AllowedConsumers
