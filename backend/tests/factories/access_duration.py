import factory

from app.abstract_data_product.type import AbstractDataProductType
from app.configuration.access_durations.enums import AccessDurationType
from app.configuration.access_durations.model import AccessDuration
from tests.factories.model_factory import ModelFactory


class AccessDurationFactory(ModelFactory[AccessDuration]):
    class Meta:
        model = AccessDuration
        sqlalchemy_get_or_create = (
            "abstract_data_product_type",
            "access_duration_type",
        )

    id = factory.Faker("uuid4")
    abstract_data_product_type = AbstractDataProductType.DATA_PRODUCT
    access_duration_type = AccessDurationType.PERMANENT
    days = None
    is_default = True
