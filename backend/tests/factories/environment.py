import factory
from faker import Faker

from app.configuration.environments.model import Environment
from tests.factories.model_factory import ModelFactory

fake = Faker()


class EnvironmentFactory(ModelFactory[Environment]):
    class Meta:
        model = Environment

    id = factory.Faker("uuid4")
    name = "dev"
    acronym = factory.Sequence(lambda _: fake.unique.word())
    context = "environment_context{{}}"
    is_default = False
