import factory

from app.explorations.model import Exploration
from tests.factories.model_factory import ModelFactory

from .data_product import (
    fake,  # shared: namespace is unique across abstract_data_products
)
from .domain import DomainFactory
from .user import UserFactory


class ExplorationFactory(ModelFactory[Exploration]):
    class Meta:
        model = Exploration

    id = factory.Faker("uuid4")
    name = factory.Sequence(lambda _: fake.unique.word())
    namespace = factory.Sequence(lambda _: fake.unique.word())
    description = factory.Faker("text", max_nb_chars=20)
    domain = factory.SubFactory(DomainFactory)
    owner = factory.SubFactory(UserFactory)
