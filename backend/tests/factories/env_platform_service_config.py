import json

import factory

from app.configuration.environments.platform_service_configurations.model import (
    EnvironmentPlatformServiceConfiguration,
)
from tests.factories.model_factory import ModelFactory

from .environment import EnvironmentFactory
from .platform import PlatformFactory
from .platform_service import PlatformServiceFactory


class EnvPlatformServiceConfigFactory(
    ModelFactory[EnvironmentPlatformServiceConfiguration]
):
    class Meta:
        model = EnvironmentPlatformServiceConfiguration

    id = factory.Faker("uuid4")
    config = json.dumps(
        [
            {
                "identifier": "identifier",
                "bucket_name": "name1",
                "bucket_arn": "arn1",
                "kms_key_arn": "kms1",
                "is_default": True,
            }
        ]
    )

    platform = factory.SubFactory(PlatformFactory)
    service = factory.SubFactory(PlatformServiceFactory)
    environment = factory.SubFactory(EnvironmentFactory)
