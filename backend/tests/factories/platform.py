import factory
from faker import Faker

from app.configuration.platforms.model import Platform
from tests.factories.model_factory import ModelFactory

fake = Faker()


class PlatformFactory(ModelFactory[Platform]):
    class Meta:
        model = Platform

    id = factory.Faker("uuid4")
    name = factory.Sequence(lambda _: fake.unique.word())
