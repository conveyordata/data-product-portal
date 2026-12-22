import factory

from app.configuration.data_product_settings.model import DataProductSetting
from tests.factories.model_factory import ModelFactory


class DataProductSettingFactory(ModelFactory[DataProductSetting]):
    class Meta:
        model = DataProductSetting

    id = factory.Faker("uuid4")
    namespace = factory.Faker("word")
    tooltip = factory.Faker("text", max_nb_chars=20)
    name = factory.Faker("word")
    type = "checkbox"
    category = factory.Faker("word")
    default = "True"
    order = factory.Faker("pyint")
    scope = "dataproduct"
