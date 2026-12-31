import factory

from app.configuration.access_durations.enums import (
    AccessDurationConsumerType,
    AccessDurationType,
)
from app.configuration.access_durations.model import AccessDuration
from tests.factories.model_factory import ModelFactory


class AccessDurationFactory(ModelFactory[AccessDuration]):
    class Meta:
        model = AccessDuration
        sqlalchemy_get_or_create = (
            "consumer_type",
            "access_duration_type",
        )

    id = factory.Faker("uuid4")
    consumer_type = AccessDurationConsumerType.DATA_PRODUCT
    access_duration_type = AccessDurationType.PERMANENT
    days = None
    is_default = True
