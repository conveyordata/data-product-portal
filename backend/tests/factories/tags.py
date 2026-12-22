import factory

from app.configuration.tags.model import Tag
from tests.factories.model_factory import ModelFactory


class TagFactory(ModelFactory[Tag]):
    class Meta:
        model = Tag

    id = factory.Faker("uuid4")
    value = factory.Faker("word")
