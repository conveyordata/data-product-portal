import json

import factory

from app.configuration.environments.platform_configurations.model import (
    EnvironmentPlatformConfiguration,
)
from tests.factories.model_factory import ModelFactory

from .environment import EnvironmentFactory
from .platform import PlatformFactory


class EnvPlatformConfigFactory(ModelFactory[EnvironmentPlatformConfiguration]):
    class Meta:
        model = EnvironmentPlatformConfiguration

    id = factory.Faker("uuid4")
    config = json.dumps(
        {"account_id": "111", "region": "us", "can_read_from": ["test"]}
    )

    platform = factory.SubFactory(PlatformFactory)
    environment = factory.SubFactory(EnvironmentFactory)
