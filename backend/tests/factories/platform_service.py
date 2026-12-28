import factory

from app.configuration.platforms.platform_services.model import PlatformService
from tests.factories.model_factory import ModelFactory

from .platform import PlatformFactory


class PlatformServiceFactory(ModelFactory[PlatformService]):
    class Meta:
        model = PlatformService

    id = factory.Faker("uuid4")
    name = factory.Faker("word")
    result_string_template = factory.Faker("word")
    technical_info_template = factory.Faker("word")

    platform = factory.SubFactory(PlatformFactory)
