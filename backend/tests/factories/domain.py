import factory

from app.configuration.domains.model import Domain
from tests.factories.model_factory import AuthorizationSyncedFactory, ModelFactory


class DomainFactory(AuthorizationSyncedFactory, ModelFactory[Domain]):
    class Meta:
        model = Domain

    id = factory.Faker("uuid4")
    name = factory.Faker("word")
    namespace = factory.Sequence(lambda n: f"domain-{n}")
    description = factory.Faker("text", max_nb_chars=20)
