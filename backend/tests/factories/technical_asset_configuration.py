import factory

from tests.factories.model_factory import ModelFactory
from tests.fixtures.fake_plugin.model import FakeTechnicalAssetConfiguration
from tests.fixtures.sizing_plugin.model import (
    SizingConfiguration,
    SizingTechnicalAssetConfiguration,
)


class TechnicalAssetConfigurationFactory(ModelFactory[FakeTechnicalAssetConfiguration]):
    class Meta:
        model = FakeTechnicalAssetConfiguration

    id = factory.Faker("uuid4")
    path = "path"
    granular = False
    table = ""


class SizingTechnicalAssetConfigurationFactory(
    ModelFactory[SizingTechnicalAssetConfiguration]
):
    class Meta:
        model = SizingTechnicalAssetConfiguration

    id = factory.Faker("uuid4")
    path = "path"


class SizingConfigurationFactory(ModelFactory[SizingConfiguration]):
    class Meta:
        model = SizingConfiguration
