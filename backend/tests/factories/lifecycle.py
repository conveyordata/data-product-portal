import factory

from app.configuration.data_product_lifecycles.model import DataProductLifecycle
from tests.factories.model_factory import ModelFactory


class LifecycleFactory(ModelFactory[DataProductLifecycle]):
    class Meta:
        model = DataProductLifecycle

    id = factory.Faker("uuid4")
    name = factory.Faker("word")
    value = factory.Faker("pyint")
    color = factory.Faker("word")
