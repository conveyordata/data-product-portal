import factory

from app.configuration.data_product_types.enums import DataProductIconKey
from app.configuration.data_product_types.model import DataProductType
from tests.factories.model_factory import ModelFactory


class DataProductTypeFactory(ModelFactory[DataProductType]):
    class Meta:
        model = DataProductType

    id = factory.Faker("uuid4")
    name = factory.Faker("word")
    description = factory.Faker("text", max_nb_chars=20)
    icon_key = DataProductIconKey.DEFAULT.value
